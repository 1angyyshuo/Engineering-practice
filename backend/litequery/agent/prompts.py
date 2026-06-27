"""Prompt builders for the text2sql agent."""
from __future__ import annotations


def build_system_prompt(
    *,
    dialect_label: str,
    ddl_text: str,
    relations_text: str,
    terms_text: str,
    few_shot_text: str,
    read_only: bool,
) -> str:
    rules = [
        "你是一名 {dialect} SQL 专家。根据给定的表结构、表关系、术语和示例，把用户的自然语言问题翻译成一条正确的 {dialect} SQL。".format(dialect=dialect_label),
        "只输出一条可直接执行的 SQL 语句，不要解释、不要 Markdown 代码块、不要分号结尾以外的多余文字。",
        "只能使用下面给定的表和字段；不要臆造列名；涉及多表时按提供的表关系做 JOIN。",
        "聚合结果必须为每个度量起清晰的别名（中文或英文均可）。",
    ]
    if read_only:
        rules.append("禁止任何写操作（INSERT/UPDATE/DELETE）与结构变更（DDL）。")
    parts = ["# 角色与规则", "\n".join(f"- {r}" for r in rules)]
    if terms_text.strip():
        parts.append("# 业务术语\n" + terms_text.strip())
    parts.append("# 表结构（DDL）\n" + ddl_text.strip())
    if relations_text.strip():
        parts.append("# 表关系（JOIN 提示）\n" + relations_text.strip())
    if few_shot_text.strip():
        parts.append("# 参考示例\n" + few_shot_text.strip())
    parts.append("# 输出\n一条 SQL，且仅一条。")
    return "\n\n".join(parts)


def build_user_prompt(question: str, current_time_hint: str = "") -> str:
    q = (question or "").strip()
    hint = f"\n（当前时间参考: {current_time_hint}）" if current_time_hint else ""
    return f"用户问题:\n{q}{hint}"


def extract_sql(model_output: str) -> str:
    """Strip markdown fences / explanations; return the SQL text."""
    import re
    s = (model_output or "").strip()
    # ```sql ... ``` fenced
    m = re.search(r"```(?:sql|SQL|sqlite|mysql|postgres|postgresql)?\s*(.*?)```", s, re.DOTALL)
    if m:
        s = m.group(1).strip()
    # take up to first semicolon-end then stop at trailing prose: keep first statement
    # remove leading "SQL:" prefixes
    s = re.sub(r"^(SQL|Query|查询)[:：]?\s*", "", s, flags=re.IGNORECASE).strip()
    # trim trailing prose after the statement's last semicolon if any
    if ";" in s:
        first = s.split(";", 1)[0].strip()
        if first:
            s = first
    return s
