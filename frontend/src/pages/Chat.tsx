import { useEffect, useState, useRef } from "react";
import {
  Layout, Button, Input, List, Card, Space, Tag, Select, Drawer, message,
  Segmented, Empty, Spin, Typography,
} from "antd";
import {
  PlusOutlined, DeleteOutlined, HistoryOutlined, SendOutlined,
} from "@ant-design/icons";
import { chatApi } from "../api/chat";
import { datasourceApi } from "../api/datasources";
import { useAuth } from "../store/auth";
import type { ChatSession, ChartConfig, DataSource } from "../types";
import SqlBlock from "../components/SqlBlock";
import ResultTable from "../components/ResultTable";
import ChartRenderer from "../components/ChartRenderer";

const { Sider, Content } = Layout;

interface LocalMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sql?: string;
  result?: { columns: { name: string }[]; rows: any[][] } | null;
  chart?: ChartConfig;
  steps?: { tool: string; summary: string; level?: string }[];
  error?: string;
  loading?: boolean;
}

export default function Chat() {
  const [datasources, setDatasources] = useState<DataSource[]>([]);
  const [dsId, setDsId] = useState<number | undefined>();
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeId, setActiveId] = useState<number | undefined>();
  const [messages, setMessages] = useState<LocalMessage[]>([]);
  const [input, setInput] = useState("");
  const [recommended, setRecommended] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const msgId = useRef(0);

  useEffect(() => {
    datasourceApi.list().then(({ data }) => {
      setDatasources(data);
      if (data.length && !dsId) setDsId(data[0].id);
    });
  }, []);

  const loadSessions = (ds?: number) => {
    chatApi.listSessions(ds).then(({ data }) => setSessions(data)).catch(() => setSessions([]));
  };

  useEffect(() => {
    loadSessions(dsId);
    setMessages([]);
    setActiveId(undefined);
    if (dsId) {
      chatApi.recommended(dsId).then(({ data }) => setRecommended(data.questions)).catch(() => setRecommended([]));
    }
  }, [dsId]);

  const newSession = async () => {
    if (!dsId) return message.warning("请先选择数据源");
    const { data } = await chatApi.createSession(dsId);
    setSessions((s) => [data, ...s]);
    setActiveId(data.id);
    setMessages([]);
    setDrawerOpen(false);
  };

  const openSession = async (id: number) => {
    setActiveId(id);
    const { data } = await chatApi.getSession(id);
    setMessages(
      (data.messages || []).map((m: any) => ({
        id: String(m.id),
        role: m.role,
        content: m.content,
        sql: m.sql,
        result: m.result,
        chart: m.chart,
        steps: m.steps,
        error: m.error,
      }))
    );
    setDrawerOpen(false);
  };

  const removeSession = async (id: number) => {
    await chatApi.removeSession(id);
    setSessions((s) => s.filter((x) => x.id !== id));
    if (activeId === id) {
      setActiveId(undefined);
      setMessages([]);
    }
  };

  const send = async (question: string) => {
    if (!question.trim() || !activeId || busy) return;
    setInput("");
    const userMsg: LocalMessage = { id: `u${++msgId.current}`, role: "user", content: question };
    const asstId = `a${++msgId.current}`;
    const asstMsg: LocalMessage = { id: asstId, role: "assistant", content: "", loading: true, steps: [] };
    setMessages((m) => [...m, userMsg, asstMsg]);
    setBusy(true);

    const patch = (p: Partial<LocalMessage>) =>
      setMessages((m) => m.map((x) => (x.id === asstId ? { ...x, ...p } : x)));

    try {
      await chatApi.ask(activeId, question, {
        onStep: (s) => patch({ steps: [...(asstMsg.steps || []), s], content: s.summary }),
        onSql: (sql) => patch({ sql }),
        onData: (d) => patch({ result: { columns: d.columns, rows: d.rows } }),
        onChart: (c) => patch({ chart: c }),
        onError: (err) => patch({ error: err }),
        onFinish: (f) => patch({ loading: false, content: f.success ? "完成" : f.error || "失败" }),
      });
    } catch (e: any) {
      patch({ loading: false, error: String(e?.message || e) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Layout style={{ background: "#fff", height: "calc(100vh - 96px)" }}>
      <Sider width={260} theme="light" style={{ borderRight: "1px solid #eee" }}>
        <div style={{ padding: 12 }}>
          <Space direction="vertical" style={{ width: "100%" }}>
            <Select
              style={{ width: "100%" }}
              placeholder="选择数据源"
              value={dsId}
              onChange={setDsId}
              options={datasources.map((d) => ({ value: d.id, label: `${d.name} (${d.type})` }))}
            />
            <Button icon={<PlusOutlined />} block onClick={newSession}>
              新对话
            </Button>
          </Space>
        </div>
        <List
          size="small"
          dataSource={sessions}
          renderItem={(s) => (
            <List.Item
              style={{
                cursor: "pointer",
                background: activeId === s.id ? "#e6f4ff" : undefined,
                padding: "8px 12px",
              }}
              onClick={() => openSession(s.id)}
              actions={[
                <Button
                  type="text"
                  size="small"
                  icon={<DeleteOutlined />}
                  onClick={(e) => {
                    e.stopPropagation();
                    removeSession(s.id);
                  }}
                />,
              ]}
            >
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                {s.title}
              </span>
            </List.Item>
          )}
        />
      </Sider>

      <Content style={{ display: "flex", flexDirection: "column", padding: 16, overflow: "hidden" }}>
        {!activeId ? (
          <div style={{ margin: "auto", textAlign: "center" }}>
            <Empty description="新建或选择一个对话开始问数" />
            {recommended.length > 0 && (
              <Card title="推荐问题" size="small" style={{ marginTop: 16, textAlign: "left" }}>
                {recommended.map((q, i) => (
                  <Tag
                    key={i}
                    color="blue"
                    style={{ margin: 4, cursor: "pointer" }}
                    onClick={() => activeId && send(q)}
                  >
                    {q}
                  </Tag>
                ))}
              </Card>
            )}
          </div>
        ) : (
          <>
            <div style={{ flex: 1, overflow: "auto", paddingRight: 8 }}>
              {messages.map((m) => (
                <MessageBubble key={m.id} m={m} />
              ))}
            </div>
            <Space.Compact style={{ marginTop: 8 }}>
              <Input
                placeholder="用自然语言提问，例如：各区域销售额"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onPressEnter={() => send(input)}
                disabled={busy}
              />
              <Button type="primary" icon={<SendOutlined />} onClick={() => send(input)} loading={busy}>
                发送
              </Button>
            </Space.Compact>
          </>
        )}
      </Content>
    </Layout>
  );
}

function MessageBubble({ m }: { m: LocalMessage }) {
  const isUser = m.role === "user";
  const [view, setView] = useState<"table" | "chart">("chart");
  return (
    <div style={{ display: "flex", justifyContent: isUser ? "flex-end" : "flex-start", marginBottom: 12 }}>
      <Card
        size="small"
        style={{ maxWidth: "80%", background: isUser ? "#e6f4ff" : "#fff" }}
        title={isUser ? "我" : "Assistant"}
      >
        {isUser ? (
          <Typography.Text>{m.content}</Typography.Text>
        ) : (
          <Space direction="vertical" style={{ width: "100%" }}>
            {m.loading && <Spin size="small" />}
            {m.steps && m.steps.length > 0 && (
              <Space wrap size={4}>
                {m.steps.map((s, i) => (
                  <Tag key={i} color={s.level === "warn" ? "orange" : "blue"}>
                    {s.tool}
                  </Tag>
                ))}
              </Space>
            )}
            {m.error && <Tag color="red">{m.error}</Tag>}
            {m.sql && <SqlBlock sql={m.sql} />}
            {m.result && m.result.rows.length > 0 && (
              <>
                {m.chart && m.chart.type !== "table" && (
                  <Segmented
                    size="small"
                    value={view}
                    onChange={(v) => setView(v as any)}
                    options={[
                      { label: "图表", value: "chart" },
                      { label: "表格", value: "table" },
                    ]}
                  />
                )}
                <div style={{ marginTop: 8 }}>
                  {view === "chart" && m.chart && m.chart.type !== "table" ? (
                    <ChartRenderer chart={m.chart} rows={m.result.rows} />
                  ) : (
                    <ResultTable columns={m.result.columns} rows={m.result.rows} />
                  )}
                </div>
              </>
            )}
          </Space>
        )}
      </Card>
    </div>
  );
}
