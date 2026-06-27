import { useEffect, useState } from "react";
import {
  Layout, Button, Select, Space, Drawer, message, Tabs, Dropdown, Input,
  Modal, Form, Tag,
} from "antd";
import {
  CaretRightOutlined, FormatPainterOutlined, SaveOutlined, ExportOutlined,
  HistoryOutlined, BulbOutlined, DownOutlined, PushpinOutlined,
} from "@ant-design/icons";
import Editor from "@monaco-editor/react";
import { sqlApi } from "../api/sql";
import { datasourceApi } from "../api/datasources";
import type { DataSource, ExecuteResult } from "../types";
import ResultTable from "../components/ResultTable";
import SqlBlock from "../components/SqlBlock";

const { Sider, Content } = Layout;

export default function Workbench() {
  const [datasources, setDatasources] = useState<DataSource[]>([]);
  const [dsId, setDsId] = useState<number | undefined>();
  const [dsType, setDsType] = useState<string>("sqlite");
  const [sql, setSql] = useState("SELECT * FROM users LIMIT 10;");
  const [result, setResult] = useState<ExecuteResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [tree, setTree] = useState<any>(null);
  const [treeOpen, setTreeOpen] = useState(true);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [saveOpen, setSaveOpen] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [aiOpen, setAiOpen] = useState(false);
  const [aiResult, setAiResult] = useState("");
  const [aiBusy, setAiBusy] = useState(false);

  useEffect(() => {
    datasourceApi.list().then(({ data }) => {
      setDatasources(data);
      if (data.length) {
        setDsId(data[0].id);
        setDsType(data[0].type);
      }
    });
  }, []);

  useEffect(() => {
    if (dsId) {
      const ds = datasources.find((d) => d.id === dsId);
      if (ds) setDsType(ds.type);
      datasourceApi.tree(dsId).then(({ data }) => setTree(data)).catch(() => setTree(null));
    }
  }, [dsId]);

  const run = async () => {
    if (!dsId) return;
    setBusy(true);
    try {
      const { data } = await sqlApi.execute(dsId, sql, false, 1000);
      setResult(data);
      if (!data.ok) message.error(data.error || "执行失败");
    } catch (e: any) {
      message.error(e?.response?.data?.detail || "执行失败");
    } finally {
      setBusy(false);
    }
  };

  const fmt = async () => {
    try {
      const { data } = await sqlApi.format(sql, dsType);
      setSql(data.sql);
    } catch {
      message.error("格式化失败（语法错误？）");
    }
  };

  const doExport = async (fmt: "csv" | "json" | "xlsx") => {
    if (!dsId) return;
    const token = localStorage.getItem("lq_token") || "";
    const resp = await fetch(`/api/sql/export?fmt=${fmt}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ datasource_id: dsId, sql }),
    });
    if (!resp.ok) return message.error("导出失败");
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `result.${fmt === "xlsx" ? "xlsx" : fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const aiAction = async (action: string) => {
    if (!dsId) return;
    setAiOpen(true);
    setAiBusy(true);
    setAiResult("");
    try {
      const { data } = await sqlApi.ai(action, dsId, sql);
      setAiResult(data.text);
    } catch {
      setAiResult("失败");
    } finally {
      setAiBusy(false);
    }
  };

  return (
    <Layout style={{ background: "#fff", height: "calc(100vh - 96px)" }}>
      <Sider width={240} theme="light" style={{ borderRight: "1px solid #eee", overflow: "auto" }}>
        <div style={{ padding: 8 }}>
          <Button size="small" onClick={() => setTreeOpen((v) => !v)} block>
            对象浏览
          </Button>
          {treeOpen && tree && <pre style={{ fontSize: 11, marginTop: 8 }}>{renderTreeText(tree)}</pre>}
        </div>
      </Sider>
      <Content style={{ padding: 12, display: "flex", flexDirection: "column", overflow: "hidden" }}>
        <Space style={{ marginBottom: 8 }} wrap>
          <Select
            style={{ width: 220 }}
            value={dsId}
            onChange={setDsId}
            options={datasources.map((d) => ({ value: d.id, label: `${d.name} (${d.type})` }))}
          />
          <Button type="primary" icon={<CaretRightOutlined />} loading={busy} onClick={run}>
            执行
          </Button>
          <Button icon={<FormatPainterOutlined />} onClick={fmt}>格式化</Button>
          <Button icon={<SaveOutlined />} onClick={() => setSaveOpen(true)}>保存</Button>
          <Dropdown
            menu={{
              items: [
                { key: "csv", label: "CSV", onClick: () => doExport("csv") },
                { key: "json", label: "JSON", onClick: () => doExport("json") },
                { key: "xlsx", label: "Excel", onClick: () => doExport("xlsx") },
              ],
            }}
          >
            <Button icon={<ExportOutlined />}>导出 <DownOutlined /></Button>
          </Dropdown>
          <Dropdown
            menu={{
              items: [
                { key: "explain", label: "解释 SQL", onClick: () => aiAction("explain") },
                { key: "optimize", label: "优化建议", onClick: () => aiAction("optimize") },
                { key: "convert", label: "方言转换", onClick: () => aiAction("convert") },
              ],
            }}
          >
            <Button icon={<BulbOutlined />}>AI 辅助 <DownOutlined /></Button>
          </Dropdown>
          <Button icon={<HistoryOutlined />} onClick={() => setHistoryOpen(true)}>历史</Button>
        </Space>

        <div style={{ flex: "0 0 220px" }}>
          <Editor
            height="220px"
            defaultLanguage="sql"
            theme="vs-dark"
            value={sql}
            onChange={(v) => setSql(v || "")}
            options={{ fontSize: 13, minimap: { enabled: false } }}
          />
        </div>

        <div style={{ flex: 1, marginTop: 8, overflow: "auto" }}>
          {result && (
            <>
              <Space style={{ marginBottom: 4 }}>
                <Tag color={result.ok ? "green" : "red"}>{result.ok ? "成功" : "失败"}</Tag>
                <Tag>{result.row_count} 行 · {result.duration_ms} ms</Tag>
                {result.truncated && <Tag color="orange">已截断</Tag>}
              </Space>
              {result.ok ? (
                <ResultTable columns={result.columns} rows={result.rows} />
              ) : (
                <SqlBlock sql={result.error} />
              )}
            </>
          )}
        </div>
      </Content>

      <Drawer title="执行历史" open={historyOpen} onClose={() => setHistoryOpen(false)} width={520}>
        <HistoryList dsId={dsId} onPick={(s) => { setSql(s); setHistoryOpen(false); }} />
      </Drawer>

      <Modal
        title="保存查询"
        open={saveOpen}
        onCancel={() => setSaveOpen(false)}
        onOk={async () => {
          if (!dsId || !saveName) return;
          await sqlApi.save({ name: saveName, sql, datasource_id: dsId, pinned: false });
          message.success("已保存");
          setSaveOpen(false);
          setSaveName("");
        }}
      >
        <Input value={saveName} onChange={(e) => setSaveName(e.target.value)} placeholder="查询名称" />
      </Modal>

      <Modal
        title="AI 辅助"
        open={aiOpen}
        onCancel={() => setAiOpen(false)}
        footer={null}
        width={640}
      >
        {aiBusy ? "生成中..." : <pre style={{ whiteSpace: "pre-wrap" }}>{aiResult}</pre>}
      </Modal>
    </Layout>
  );
}

function renderTreeText(n: any, depth = 0): string {
  let out = `${"  ".repeat(depth)}${n.name}\n`;
  for (const c of n.children || []) out += renderTreeText(c, depth + 1);
  return out;
}

function HistoryList({ dsId, onPick }: { dsId?: number; onPick: (s: string) => void }) {
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => {
    sqlApi.history(dsId).then(({ data }) => setItems(data)).catch(() => setItems([]));
  }, [dsId]);
  return (
    <div>
      {items.map((h) => (
        <div key={h.id} style={{ marginBottom: 8, cursor: "pointer" }} onClick={() => onPick(h.sql)}>
          <Tag color={h.success ? "green" : "red"}>{h.success ? "成功" : "失败"}</Tag>
          <Tag>{h.row_count} 行</Tag>
          <code style={{ display: "block", fontSize: 12, marginTop: 4 }}>{h.sql}</code>
        </div>
      ))}
    </div>
  );
}
