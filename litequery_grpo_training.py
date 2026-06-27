# Copyright (c) Microsoft. All rights reserved.

"""Single-file GRPO training entry for the LiteQuery Text2SQL Agent.

This file integrates the training pieces that were previously split across:

- train_sql_agent.py
- train_sql_agent_3b.py
- sql_agent_pure.py

Core pipeline:

Spider sample -> schema loading -> SQL Agent write/execute/check/rewrite
-> Spider execution reward -> Agent-Lightning + VERL/GRPO update.

Typical command:

python litequery_grpo_training.py \
    --model-path Qwen/Qwen2.5-Coder-3B-Instruct \
    --train-batch-size 32 \
    --ppo-mini-batch-size 32 \
    --ppo-micro-batch-size-per-gpu 4 \
    --rollout-n 4 \
    --max-prompt-length 4096 \
    --max-response-length 2048 \
    --gpu-memory-utilization 0.8 \
    --logger console wandb
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, cast

logger = logging.getLogger(__name__)

try:
    import agentlightning as agl

    agl.setup_logging(apply_to=[__name__])
except ModuleNotFoundError:
    agl = None  # type: ignore


def extract_sql(content: str) -> str:
    """Extract SQL from a markdown fenced code block if the model used one."""
    result = None
    for match in re.finditer(r".*```\w*\n(.*?)\n```.*", content, re.DOTALL):
        result = match.group(1).strip()
    return result or content.strip()


class PureSQLAgent:
    """Pure Python SQL Agent used inside each rollout.

    It avoids LangChain/LangGraph dependencies and keeps the interview/report
    story easy to explain: write query, execute query, check query, rewrite
    query, then return the final SQL.
    """

    def __init__(
        self,
        db_path: str,
        max_turns: int = 3,
        debug: bool = False,
        db_schema: str | None = None,
        endpoint: str | None = None,
        verl_replacement: Dict[str, Any] | None = None,
        table_info_truncate: int = 4096,
        execution_truncate: int = 4096,
    ) -> None:
        self.db_path = db_path.replace("sqlite:///", "") if db_path.startswith("sqlite:///") else db_path
        self.db_schema = db_schema
        self.debug = debug
        self.max_turns = max_turns
        self.table_info_truncate = table_info_truncate
        self.execution_truncate = execution_truncate
        self.endpoint = endpoint or os.environ.get("OPENAI_API_BASE")
        self.api_key = os.environ.get("OPENAI_API_KEY", "dummy")

        if verl_replacement is not None:
            self.model_name = verl_replacement["model"]
            self.temperature = verl_replacement.get("temperature", 0.0)
        else:
            self.model_name = os.environ.get("MODEL", "gpt-4.1-mini")
            self.temperature = 0.0

        try:
            from openai import OpenAI
        except ModuleNotFoundError as exc:
            raise RuntimeError("The openai package is required to run rollouts.") from exc

        self.client = OpenAI(base_url=self.endpoint, api_key=self.api_key)

    def get_table_info(self) -> str:
        """Read CREATE TABLE statements from the rollout SQLite database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='table';")
            tables = cursor.fetchall()
            conn.close()

            schema_lines = [sql + ";" for _, sql in tables if sql]
            table_info = "\n\n".join(schema_lines)
            if len(table_info) > self.table_info_truncate:
                table_info = table_info[: self.table_info_truncate] + "\n... (truncated)"
            return table_info
        except Exception as exc:
            logger.error("Failed to get table info via sqlite: %s", exc)
            if self.db_schema:
                if len(self.db_schema) > self.table_info_truncate:
                    return self.db_schema[: self.table_info_truncate] + "\n... (truncated)"
                return self.db_schema
            return "No schema available."

    def execute_query_db(self, query: str) -> str:
        """Execute SQL in SQLite and return either rows or the error string."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(query)
            results = cursor.fetchall()
            conn.close()
            return str(results)
        except Exception as exc:
            return f"Error: {exc}"

    def invoke_prompt(self, messages: List[Dict[str, str]]) -> str:
        """Call the rollout LLM through the OpenAI-compatible endpoint."""
        if self.debug:
            for message in messages:
                logger.info("[%s] %s", message["role"].upper(), message["content"])

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=self.temperature,
                max_tokens=2048,
            )
            content = response.choices[0].message.content or ""
        except Exception as exc:
            logger.error("Failed to invoke prompt: %s", exc)
            content = "SELECT 1;"

        if self.debug:
            logger.info("[MODEL] %s", content)
        return content

    def run(self, question: str) -> Dict[str, Any]:
        """Run write -> execute -> check -> rewrite until correct or max_turns."""
        table_info = self.get_table_info()
        dialect = "sqlite"

        write_system_prompt = f"""You are an agent designed to interact with a SQL database.
Given an input question, create a syntactically correct {dialect} query to run to help find the answer.

Pay attention to use only the column names that you can see in the schema description.
Be careful to not query for columns that do not exist.
Also, pay attention to which column is in which table.

## Table Schema ##

Only use the following tables:
{table_info}

## Output Format ##

Respond in the following format:

```{dialect}
GENERATED QUERY
```"""
        messages = [
            {"role": "system", "content": write_system_prompt},
            {"role": "user", "content": f"Question: {question}"},
        ]

        content = self.invoke_prompt(messages)
        query = extract_sql(content)
        execution = self.execute_query_db(query)
        num_turns = 1

        while num_turns < self.max_turns:
            execution_for_prompt = (
                execution[: self.execution_truncate] + "\n... (truncated)"
                if len(execution) > self.execution_truncate
                else execution
            )

            check_system_prompt = f"""You are a SQL expert with a strong attention to detail.
Double check the {dialect} query for common mistakes, including:
- Using NOT IN with NULL values
- Using UNION when UNION ALL should have been used
- Using BETWEEN for exclusive ranges
- Data type mismatch in predicates
- Properly quoting identifiers
- Using the correct number of arguments for functions
- Casting to the correct data type
- Using the proper columns for joins
- Explicit query execution failures
- Clearly unreasonable query execution results

## Table Schema ##

{table_info}

## Output Format ##

If any mistakes from the list above are found, list each error clearly.
After listing mistakes (if any), conclude with ONE of the following exact phrases:
- If mistakes are found: THE QUERY IS INCORRECT.
- If no mistakes are found: THE QUERY IS CORRECT.

DO NOT write the corrected query in the response. You only need to report the mistakes."""

            check_user_prompt = f"""Question: {question}

Query:

```{dialect}
{query}
```

Execution result:

```
{execution_for_prompt}
```"""
            feedback = self.invoke_prompt(
                [
                    {"role": "system", "content": check_system_prompt},
                    {"role": "user", "content": check_user_prompt},
                ]
            )

            if "THE QUERY IS CORRECT" in feedback:
                if "THE QUERY IS INCORRECT" in feedback:
                    if feedback.rfind("THE QUERY IS CORRECT") > feedback.rfind("THE QUERY IS INCORRECT"):
                        break
                else:
                    break

            rewrite_system_prompt = f"""You are an agent designed to interact with a SQL database.
Rewrite the previous {dialect} query to fix errors based on the provided feedback.
The goal is to answer the original question.
Make sure to address all points in the feedback.

Pay attention to use only the column names that you can see in the schema description.
Be careful to not query for columns that do not exist.
Also, pay attention to which column is in which table.

## Table Schema ##

Only use the following tables:
{table_info}

## Output Format ##

Respond in the following format:

```{dialect}
REWRITTEN QUERY
```"""
            rewrite_user_prompt = f"""Question: {question}

## Previous query ##

```{dialect}
{query}
```

## Previous execution result ##

```
{execution_for_prompt}
```

## Feedback ##

{feedback}

Please rewrite the query to address the feedback."""

            content = self.invoke_prompt(
                [
                    {"role": "system", "content": rewrite_system_prompt},
                    {"role": "user", "content": rewrite_user_prompt},
                ]
            )
            rewritten_query = extract_sql(content)
            query = rewritten_query or query
            execution = self.execute_query_db(query)
            num_turns += 1

        return {
            "question": question,
            "query": query,
            "execution": execution,
            "num_turns": num_turns,
        }


def evaluate_query(query: str, ground_truth: str, database: str, raise_on_error: bool = True) -> float:
    """Spider execution-match reward: 1.0 if result equals gold result else 0.0."""
    try:
        from spider_eval.exec_eval import eval_exec_match

        database = os.path.abspath(database)
        if not os.path.exists(database):
            raise FileNotFoundError(f"Database file {database} does not exist.")

        exec_score = eval_exec_match(
            db=database,
            p_str=query,
            g_str=ground_truth,
            plug_value=False,
            keep_distinct=False,
            progress_bar_for_each_datapoint=False,
        )
        return 1.0 if exec_score == 1 else 0.0
    except Exception as exc:
        if raise_on_error:
            raise
        logger.exception("Error evaluating query: %s", exc)
        return 0.0


if agl is not None:
    LitAgentBase = agl.LitAgent[Dict[str, Any]]
else:
    LitAgentBase = object


class LiteQuerySQLAgent(LitAgentBase):  # type: ignore[misc, valid-type]
    """Agent-Lightning wrapper that turns Spider samples into RL rewards."""

    def __init__(
        self,
        trained_agents: Optional[str] = r"write",
        val_temperature: Optional[float] = None,
        max_turns: int = 3,
        table_info_truncate: int = 4096,
        execution_truncate: int = 4096,
    ) -> None:
        if agl is None:
            raise RuntimeError("The agentlightning package is required to train the agent.")
        super().__init__(trained_agents=trained_agents)
        self.val_temperature = val_temperature
        self.spider_dir = os.environ.get("VERL_SPIDER_DATA_DIR", "data")
        self.max_turns = max_turns
        self.table_info_truncate = table_info_truncate
        self.execution_truncate = execution_truncate

    def _database_path(self, task: Dict[str, Any], mode: str) -> str:
        db_root = "database" if mode == "train" else "test_database"
        return os.path.join(self.spider_dir, db_root, task["db_id"], task["db_id"] + ".sqlite")

    def rollout(
        self,
        task: Dict[str, Any],
        resources: Any,
        rollout: Any,
    ) -> float | None:
        question = task["question"]
        ground_truth = task["query"]
        original_db_path = self._database_path(task, rollout.mode)
        start_time = time.time()
        llm = cast(Any, resources["main_llm"])

        if not os.path.exists(original_db_path):
            logger.error("Database %s does not exist. Skipping.", original_db_path)
            return None

        schema_path = os.path.join(os.path.dirname(original_db_path), "schema.sql")
        if os.path.exists(schema_path):
            schema = Path(schema_path).read_text(encoding="utf-8", errors="ignore")
        else:
            schema = "No schema available."

        rollout_id = rollout.rollout_id

        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = os.path.join(temp_dir, os.path.basename(original_db_path))
            shutil.copyfile(original_db_path, db_path)

            temperature = self.val_temperature
            if temperature is None:
                temperature = llm.sampling_parameters.get("temperature", 0.0)

            if rollout.mode == "train":
                verl_replacement = {"model": llm.model, **llm.sampling_parameters}
            else:
                verl_replacement = {"model": llm.model, "temperature": temperature}

            agent = PureSQLAgent(
                db_path=db_path,
                max_turns=self.max_turns,
                table_info_truncate=self.table_info_truncate,
                execution_truncate=self.execution_truncate,
                debug=False,
                db_schema=schema,
                endpoint=llm.get_base_url(rollout.rollout_id, rollout.attempt.attempt_id),
                verl_replacement=verl_replacement,
            )

            try:
                result = agent.run(question)
            except Exception as exc:
                logger.exception("[Rollout %s] Agent invocation failed: %s", rollout_id, exc)
                return None

            logger.info("[Rollout %s] Question: %s", rollout_id, question)
            logger.info("[Rollout %s] Generated SQL: %s", rollout_id, result["query"])

        end_time_rollout = time.time()

        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = os.path.join(temp_dir, os.path.basename(original_db_path))
            shutil.copyfile(original_db_path, db_path)
            reward = evaluate_query(result["query"], ground_truth, db_path, raise_on_error=False)

        end_time_eval = time.time()
        logger.info("[Rollout %s] Reward: %s", rollout_id, reward)
        logger.info("[Rollout %s] Rollout time: %.2fs", rollout_id, end_time_rollout - start_time)
        logger.info("[Rollout %s] Eval time: %.2fs", rollout_id, end_time_eval - end_time_rollout)
        return reward


def build_grpo_config(args: argparse.Namespace) -> Dict[str, Any]:
    """Build the VERL/GRPO config used by Agent-Lightning."""
    return {
        "algorithm": {
            "adv_estimator": "grpo",
            "use_kl_in_reward": False,
        },
        "data": {
            "train_files": args.train_files,
            "val_files": args.val_files,
            "train_batch_size": args.train_batch_size,
            "max_prompt_length": args.max_prompt_length,
            "max_response_length": args.max_response_length,
            "truncation": "error",
        },
        "actor_rollout_ref": {
            "rollout": {
                "tensor_model_parallel_size": args.tensor_model_parallel_size,
                "n": args.rollout_n,
                "log_prob_micro_batch_size_per_gpu": args.log_prob_micro_batch_size_per_gpu,
                "multi_turn": {"format": "hermes"},
                "name": "vllm",
                "gpu_memory_utilization": args.gpu_memory_utilization,
                "engine_kwargs": {
                    "vllm": {
                        "enable_auto_tool_choice": True,
                        "tool_call_parser": "hermes",
                    }
                },
            },
            "actor": {
                "ppo_mini_batch_size": args.ppo_mini_batch_size,
                "ppo_micro_batch_size_per_gpu": args.ppo_micro_batch_size_per_gpu,
                "optim": {"lr": args.learning_rate},
                "use_kl_loss": False,
                "kl_loss_coef": 0.0,
                "entropy_coeff": 0,
                "clip_ratio_low": 0.2,
                "clip_ratio_high": 0.3,
                "fsdp_config": {
                    "param_offload": True,
                    "optimizer_offload": True,
                },
            },
            "ref": {
                "log_prob_micro_batch_size_per_gpu": args.ref_log_prob_micro_batch_size_per_gpu,
                "fsdp_config": {"param_offload": True},
            },
            "model": {
                "path": args.model_path,
                "torch_dtype": "bfloat16",
                "use_remove_padding": True,
                "enable_gradient_checkpointing": True,
            },
        },
        "trainer": {
            "n_gpus_per_node": args.n_gpus_per_node,
            "val_before_train": True,
            "critic_warmup": 0,
            "logger": args.logger,
            "project_name": args.project_name,
            "experiment_name": args.experiment_name,
            "nnodes": 1,
            "save_freq": args.save_freq,
            "test_freq": args.test_freq,
            "total_epochs": args.total_epochs,
        },
    }


def train(config: Dict[str, Any], active_agent: Optional[str], n_runners: int, max_turns: int) -> None:
    """Start Agent-Lightning training."""
    if agl is None:
        raise RuntimeError("The agentlightning package is required to train the agent.")
    try:
        import pandas as pd
    except ModuleNotFoundError as exc:
        raise RuntimeError("The pandas package is required to read parquet datasets.") from exc

    agent = LiteQuerySQLAgent(max_turns=max_turns)
    algorithm = agl.VERL(config)
    trainer = agl.Trainer(n_runners=n_runners, algorithm=algorithm, adapter={"agent_match": active_agent})
    print("Adapter agent match acknowledged:", trainer.adapter.agent_match)

    train_data = pd.read_parquet(config["data"]["train_files"]).to_dict(orient="records")
    val_data = pd.read_parquet(config["data"]["val_files"]).to_dict(orient="records")
    trainer.fit(agent, train_dataset=train_data, val_dataset=val_data)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train LiteQuery Text2SQL Agent with GRPO.")

    parser.add_argument("--model-path", default="Qwen/Qwen2.5-Coder-3B-Instruct")
    parser.add_argument("--train-files", default="data/train_spider.parquet")
    parser.add_argument("--val-files", default="data/test_dev_500.parquet")
    parser.add_argument("--train-batch-size", type=int, default=32)
    parser.add_argument("--rollout-n", type=int, default=4)
    parser.add_argument("--ppo-mini-batch-size", type=int, default=32)
    parser.add_argument("--ppo-micro-batch-size-per-gpu", type=int, default=4)
    parser.add_argument("--log-prob-micro-batch-size-per-gpu", type=int, default=4)
    parser.add_argument("--ref-log-prob-micro-batch-size-per-gpu", type=int, default=8)
    parser.add_argument("--max-prompt-length", type=int, default=4096)
    parser.add_argument("--max-response-length", type=int, default=2048)
    parser.add_argument("--learning-rate", type=float, default=1e-6)
    parser.add_argument("--gpu-memory-utilization", type=float, default=0.8)
    parser.add_argument("--tensor-model-parallel-size", type=int, default=1)
    parser.add_argument("--n-gpus-per-node", type=int, default=1)
    parser.add_argument("--n-runners", type=int, default=10)
    parser.add_argument("--max-turns", type=int, default=3)
    parser.add_argument("--total-epochs", type=int, default=2)
    parser.add_argument("--test-freq", type=int, default=32)
    parser.add_argument("--save-freq", type=int, default=256)
    parser.add_argument("--project-name", default="AgentLightning")
    parser.add_argument("--experiment-name", default="train_sql_agent")
    parser.add_argument("--logger", nargs="+", default=["console", "wandb"])
    parser.add_argument("--active-agent", default=None)
    parser.add_argument("--print-config-only", action="store_true")

    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = build_grpo_config(args)

    print("Starting LiteQuery Text2SQL GRPO training")
    print(f"Model: {config['actor_rollout_ref']['model']['path']}")
    print(f"Train batch size: {config['data']['train_batch_size']}")
    print(f"Rollout n: {config['actor_rollout_ref']['rollout']['n']}")
    print(f"Max prompt/response: {config['data']['max_prompt_length']} / {config['data']['max_response_length']}")

    if args.print_config_only:
        import pprint

        pprint.pp(config)
        return

    train(config, args.active_agent, args.n_runners, args.max_turns)


if __name__ == "__main__":
    main()
