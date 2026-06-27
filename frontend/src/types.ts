export interface DataSource {
  id: number;
  name: string;
  type: "mysql" | "postgresql" | "sqlite";
  host: string;
  port: number;
  db_name: string;
  file_path: string;
  username: string;
  read_only: boolean;
  scope_config: Record<string, unknown>;
  description: string;
}

export interface TreeNode {
  id: string;
  name: string;
  type: string;
  meta: Record<string, any>;
  children: TreeNode[];
}

export interface ColumnInfo {
  name: string;
  type: string;
  nullable: boolean;
  primary_key: boolean;
  default: string | null;
  comment: string;
}

export interface TableSchema {
  schema: string | null;
  name: string;
  full_name: string;
  kind: string;
  comment: string;
  columns: ColumnInfo[];
}

export interface ExecuteResult {
  columns: { name: string; type: string }[];
  rows: any[][];
  row_count: number;
  truncated: boolean;
  duration_ms: number;
  message: string;
  ok: boolean;
  error: string;
}

export interface ChartConfig {
  type: "table" | "bar" | "line" | "pie";
  title: string;
  columns: { name: string; type: string }[];
  axis: {
    x?: { field: string };
    y?: { field: string }[];
    name?: { field: string };
    value?: { field: string };
  };
}

export interface ChatSession {
  id: number;
  title: string;
  datasource_id: number;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: number;
  session_id: number;
  role: "user" | "assistant" | "tool";
  content: string;
  sql: string;
  result: { columns: { name: string }[]; rows: any[][] } | null;
  chart: ChartConfig;
  steps: { tool: string; summary: string; level?: string }[];
  error: string;
  created_at: string;
}

export interface Terminology {
  id: number;
  datasource_id: number;
  term: string;
  aliases: string[];
  mapping_sql: string;
  table_name: string;
  note: string;
  enabled: boolean;
}

export interface Relation {
  id: number;
  datasource_id: number;
  from_table: string;
  to_table: string;
  join_type: string;
  on_condition: string;
  note: string;
}

export interface Scope {
  id: number;
  datasource_id: number;
  scene: string;
  included_tables: string[];
  description: string;
}

export interface Metric {
  id: number;
  datasource_id: number;
  name: string;
  description: string;
  formula_sql: string;
  owner_table: string;
  tags: string[];
}

export interface Annotation {
  id: number;
  datasource_id: number;
  table_name: string;
  column_name: string;
  comment: string;
}

export interface EvalCase {
  id: number;
  datasource_id: number;
  question: string;
  gold_sql: string;
  tags: string[];
}

export interface EvalResult {
  total: number;
  passed: number;
  accuracy: number;
  per_datasource: Record<string, { total: number; pass: number; accuracy: number }>;
  results: {
    case_id: number;
    datasource_id: number;
    question: string;
    gold_sql: string;
    pred_sql: string;
    match: boolean;
    reason: string;
  }[];
}

export interface AiModel {
  id: number;
  name: string;
  kind: string;
  base_url: string;
  model_name: string;
  is_default: boolean;
  is_mock: boolean;
  extra_config: Record<string, any>;
  has_api_key: boolean;
}
