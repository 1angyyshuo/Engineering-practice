# LiteQuery-RL GRPO Text2SQL Agent Training

本目录下的 `litequery_grpo_training.py` 是 LiteQuery-RL 项目的训练整合脚本。它把原本分散在多个文件中的训练入口、SQL Agent 交互逻辑、Spider execution reward 和 VERL/GRPO 配置整理到一个文件中，便于复现实验、汇报展示和后续修改。

## 1. 项目定位

本训练脚本用于训练一个面向 Spider Text2SQL 任务的 SQL Agent。核心目标不是让模型只做单轮 SQL 生成，而是让模型在真实 SQLite 数据库环境中完成多轮闭环：

```text
自然语言问题
  -> 读取数据库 schema
  -> write_query 生成初始 SQL
  -> execute_query 执行 SQL
  -> check_query 检查错误和结果合理性
  -> rewrite_query 根据反馈重写 SQL
  -> Spider execution reward
  -> GRPO 更新模型策略
```

最终训练得到的能力可以用于 LiteQuery Web 系统中的自然语言问数、SQL 纠错和评测闭环。

## 2. 文件说明

核心文件：

```text
litequery_grpo_training.py
```

它整合了以下原始文件中的关键逻辑：

| 原文件 | 整合内容 |
|---|---|
| `train_sql_agent.py` | Agent-Lightning + VERL 训练入口、GRPO 配置 |
| `train_sql_agent_3b.py` | Qwen2.5-Coder-3B-Instruct 训练参数 |
| `sql_agent_pure.py` | Pure Python SQL Agent、多轮生成/检查/重写流程 |
| `spider_eval/exec_eval.py` | Spider execution match reward |

保留原始文件是为了方便对照；真正汇报和复现实验时，可以优先看 `litequery_grpo_training.py`。

## 3. 数据要求

默认数据路径如下：

```text
data/train_spider.parquet
data/test_dev_500.parquet
data/database/{db_id}/{db_id}.sqlite
data/test_database/{db_id}/{db_id}.sqlite
```

每条训练样本至少需要包含三个字段：

| 字段 | 含义 | 用途 |
|---|---|---|
| `db_id` | 数据库 ID | 定位 Spider SQLite 数据库和 schema |
| `question` | 自然语言问题 | 输入给 SQL Agent |
| `query` | 标准 SQL | 不输入模型，仅用于 reward 计算 |

注意：`db_id` 本身不包含表结构，它只是数据库索引。训练时会根据 `db_id` 找到 SQLite 数据库，并从数据库中读取 `CREATE TABLE` schema。

## 4. 训练环境

建议环境：

```text
Python 3.10+
CUDA GPU
Qwen2.5-Coder-3B-Instruct
Agent-Lightning
VERL
vLLM
pandas
openai
pyarrow
```

本项目实验中使用的核心训练配置：

| 配置项 | 默认值 | 说明 |
|---|---:|---|
| `model_path` | `Qwen/Qwen2.5-Coder-3B-Instruct` | 基础模型 |
| `train_batch_size` | 32 | 每个 step 采样 32 个原始问题 |
| `rollout_n` | 4 | 每个问题采样 4 条 Agent 轨迹 |
| `ppo_mini_batch_size` | 32 | PPO/GRPO 策略更新 mini batch |
| `ppo_micro_batch_size_per_gpu` | 4 | 控制单次反向传播显存峰值 |
| `max_prompt_length` | 4096 | 保留 schema 与多轮上下文 |
| `max_response_length` | 2048 | 控制模型最大输出长度 |
| `learning_rate` | `1e-6` | 强化学习阶段保守更新 |
| `gpu_memory_utilization` | 0.8 | vLLM 显存使用比例 |
| `total_epochs` | 2 | 训练轮数 |

## 5. 快速查看配置

如果只想确认配置是否正确，不真正启动训练，可以运行：

```powershell
python litequery_grpo_training.py --print-config-only --logger console
```

该命令会打印 GRPO、rollout、actor、ref model 和 trainer 的完整配置。

## 6. 启动训练

默认训练命令：

```powershell
python litequery_grpo_training.py --logger console wandb
```

如果只使用控制台日志：

```powershell
python litequery_grpo_training.py --logger console
```

指定实验名：

```powershell
python litequery_grpo_training.py ^
  --experiment-name spider_3b_4096_multiturn ^
  --logger console wandb
```

调整 batch size：

```powershell
python litequery_grpo_training.py ^
  --train-batch-size 32 ^
  --ppo-mini-batch-size 32 ^
  --ppo-micro-batch-size-per-gpu 4 ^
  --rollout-n 4
```

## 7. 一个 step 里发生了什么

以默认配置为例：

```text
train_batch_size = 32
rollout_n = 4
ppo_mini_batch_size = 32
ppo_micro_batch_size_per_gpu = 4
```

含义是：

```text
1 个训练 step
  -> 取 32 个 Spider 问题
  -> 每个问题采样 4 条 SQL Agent 轨迹
  -> 共得到约 128 条 rollout
  -> 每组 4 条结果做 GRPO 相对奖励比较
  -> 再切成 mini batch / micro batch 做策略更新
```

因此，一个 step 不是简单训练 32 条 SQL，而是基于 32 个问题生成约 128 条可执行轨迹，然后根据执行结果 reward 更新模型。

## 8. Agent 逻辑

`PureSQLAgent` 是训练时真正执行 Text2SQL 任务的智能体。它包含三个核心阶段。

第一步，生成 SQL：

```text
question + schema -> write_query -> SQL
```

第二步，执行 SQL：

```text
SQL -> SQLite -> rows 或 error
```

第三步，检查与重写：

```text
query + execution + schema -> check_query
如果有问题：
query + execution + feedback -> rewrite_query
```

循环最多执行 `max_turns` 轮，默认值为 3。

## 9. Reward 设计

训练使用 Spider execution match 作为 outcome-based reward：

```text
reward = 1.0  如果预测 SQL 与标准 SQL 执行结果一致
reward = 0.0  否则
```

对应代码位置：

```text
evaluate_query()
```

这种 reward 的优点是客观、可验证，并且允许不同写法但语义等价的 SQL 被判为正确。缺点是奖励较稀疏，模型难以知道错误具体来自表选择、字段选择、JOIN 条件还是聚合逻辑。

## 10. 为什么复制 SQLite 到临时目录

每次 rollout 都会把原始数据库复制到临时目录：

```text
原始 Spider SQLite
  -> tempfile 临时数据库副本
  -> Agent 执行 SQL
```

这样做有三个原因：

- 避免多个 rollout worker 并发访问同一个数据库文件；
- 防止模型生成的 SQL 影响原始数据库；
- 保证每条轨迹的执行环境相互隔离。

## 11. 关键命令行参数

| 参数 | 默认值 | 说明 |
|---|---:|---|
| `--model-path` | `Qwen/Qwen2.5-Coder-3B-Instruct` | 基础模型路径 |
| `--train-files` | `data/train_spider.parquet` | 训练集 |
| `--val-files` | `data/test_dev_500.parquet` | 验证集 |
| `--train-batch-size` | 32 | 原始问题 batch size |
| `--rollout-n` | 4 | 每个问题采样轨迹数 |
| `--max-turns` | 3 | Agent 最大修复轮次 |
| `--max-prompt-length` | 4096 | prompt 最大长度 |
| `--max-response-length` | 2048 | response 最大长度 |
| `--gpu-memory-utilization` | 0.8 | vLLM 显存比例 |
| `--total-epochs` | 2 | 训练 epoch |
| `--logger` | `console wandb` | 日志后端 |
| `--print-config-only` | false | 只打印配置，不启动训练 |

## 12. 汇报时可以这样解释

可以用下面这段话介绍代码：

> 这个训练脚本把 Text2SQL 建模成一个可执行环境里的 Agent 强化学习问题。每条 Spider 样本先根据 `db_id` 找到对应数据库和 schema，然后 SQL Agent 进行生成、执行、检查和重写。最终 SQL 和标准 SQL 在同一个数据库中执行，如果结果一致就得到 1 分，否则 0 分。GRPO 对同一个问题的多条 rollout 做组内相对比较，不需要额外 Critic 模型，最后通过 VERL 更新 Qwen2.5-Coder-3B 的生成策略。

## 13. 常见问题

### Q1：为什么不用直接 SFT？

SFT 只能学习标准 SQL 的表面形式，不能利用数据库执行反馈。Text2SQL 的最终目标是执行结果正确，因此本项目使用 execution reward 直接优化最终效果。

### Q2：check_query 和 reward 有什么区别？

`check_query` 是 Agent 中间过程，用来给模型提供错误反馈；reward 是最终评测信号，由 Spider evaluator 根据预测 SQL 和标准 SQL 的执行结果决定。

### Q3：为什么 reward 会波动？

因为 reward 是 0/1 二值执行奖励，复杂 SQL 很容易全错，导致训练初期 batch 内 reward 波动较大。可以通过课程学习、更多有效采样和更细粒度 reward 缓解。

### Q4：为什么要开 4096 prompt length？

Text2SQL 需要输入数据库 schema，多轮交互还会带上执行反馈和检查反馈。2048 容易截断 schema 或历史反馈，4096 能保留更多上下文。

### Q5：这个文件可以直接替代原来的训练代码吗？

它适合作为整理后的主训练入口。原文件仍可保留作为参考；如果后续实验继续迭代，建议优先在 `litequery_grpo_training.py` 中修改参数和流程。

