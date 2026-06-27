import { useEffect, useState } from "react";
import {
  Tabs, Table, Button, Modal, Form, Input, Select, Space, Tag, Popconfirm,
  message, Card, Divider, InputNumber,
} from "antd";
import { PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined } from "@ant-design/icons";
import { datasourceApi } from "../api/datasources";
import { semanticApi } from "../api/semantic";
import type { DataSource, Terminology, Relation, Scope, Metric, Annotation } from "../types";

export default function Semantic() {
  const [datasources, setDatasources] = useState<DataSource[]>([]);
  const [dsId, setDsId] = useState<number | undefined>();
  const [tab, setTab] = useState("terminology");

  useEffect(() => {
    datasourceApi.list().then(({ data }) => {
      setDatasources(data);
      if (data.length) setDsId(data[0].id);
    });
  }, []);

  return (
    <Card
      title="语义治理层"
      extra={
        <Select
          style={{ width: 240 }}
          value={dsId}
          onChange={setDsId}
          options={datasources.map((d) => ({ value: d.id, label: `${d.name} (${d.type})` }))}
        />
      }
    >
      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          { key: "terminology", label: "术语表", children: dsId && <TerminologyTab dsId={dsId} /> },
          { key: "relations", label: "表关系", children: dsId && <RelationTab dsId={dsId} /> },
          { key: "scope", label: "知识范围", children: dsId && <ScopeTab dsId={dsId} /> },
          { key: "metrics", label: "指标库", children: dsId && <MetricTab dsId={dsId} /> },
          { key: "annotations", label: "字段注释", children: dsId && <AnnotationTab dsId={dsId} /> },
          { key: "rag", label: "向量检索", children: dsId && <RagTab dsId={dsId} /> },
        ]}
      />
    </Card>
  );
}

function useDs(dsId: number) {
  return { dsId };
}

function TerminologyTab({ dsId }: { dsId: number }) {
  const [items, setItems] = useState<Terminology[]>([]);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Terminology | null>(null);
  const [form] = Form.useForm();
  const load = () => semanticApi.terminology.list(dsId).then(({ data }) => setItems(data));
  useEffect(() => { load(); }, [dsId]);

  const save = async () => {
    const v = await form.validateFields();
    v.aliases = typeof v.aliases === "string" ? (v.aliases || "").split(/[,，]/).filter(Boolean) : v.aliases;
    if (editing) await semanticApi.terminology.update(editing.id, { ...v, datasource_id: dsId });
    else await semanticApi.terminology.create({ ...v, datasource_id: dsId });
    setOpen(false); message.success("已保存"); load();
  };

  const cols = [
    { title: "术语", dataIndex: "term" },
    { title: "别名", dataIndex: "aliases", render: (a: string[]) => a?.map((x) => <Tag key={x}>{x}</Tag>) },
    { title: "映射", dataIndex: "mapping_sql" },
    { title: "表", dataIndex: "table_name" },
    { title: "说明", dataIndex: "note" },
    { title: "启用", dataIndex: "enabled", render: (v: boolean) => (v ? <Tag color="green">是</Tag> : <Tag>否</Tag>) },
    {
      title: "操作", render: (_: any, r: Terminology) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditing(r); form.setFieldsValue({ ...r, aliases: r.aliases?.join(", ") }); setOpen(true); }} />
          <Popconfirm title="删除？" onConfirm={async () => { await semanticApi.terminology.remove(r.id); load(); }}>
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <>
      <Button icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); form.setFieldsValue({ enabled: true }); setOpen(true); }} style={{ marginBottom: 12 }}>新增术语</Button>
      <Table rowKey="id" columns={cols} dataSource={items} size="small" pagination={{ pageSize: 10 }} />
      <Modal title={editing ? "编辑术语" : "新增术语"} open={open} onCancel={() => setOpen(false)} onOk={save} width={560}>
        <Form form={form} layout="vertical">
          <Form.Item name="term" label="术语" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="aliases" label="别名（逗号分隔）"><Input /></Form.Item>
          <Form.Item name="mapping_sql" label="映射 SQL / 表达式"><Input /></Form.Item>
          <Form.Item name="table_name" label="所属表"><Input /></Form.Item>
          <Form.Item name="note" label="说明"><Input.TextArea rows={2} /></Form.Item>
          <Form.Item name="enabled" label="启用" valuePropName="checked"><Select options={[{ value: true, label: "启用" }, { value: false, label: "禁用" }]} /></Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function RelationTab({ dsId }: { dsId: number }) {
  const [items, setItems] = useState<Relation[]>([]);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Relation | null>(null);
  const [form] = Form.useForm();
  const load = () => semanticApi.relations.list(dsId).then(({ data }) => setItems(data));
  useEffect(() => { load(); }, [dsId]);
  const save = async () => {
    const v = await form.validateFields();
    if (editing) await semanticApi.relations.update(editing.id, { ...v, datasource_id: dsId });
    else await semanticApi.relations.create({ ...v, datasource_id: dsId });
    setOpen(false); message.success("已保存"); load();
  };
  const cols = [
    { title: "From", dataIndex: "from_table" },
    { title: "Join", dataIndex: "join_type", render: (v: string) => <Tag>{v}</Tag> },
    { title: "To", dataIndex: "to_table" },
    { title: "ON", dataIndex: "on_condition" },
    { title: "说明", dataIndex: "note" },
    {
      title: "操作", render: (_: any, r: Relation) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditing(r); form.setFieldsValue(r); setOpen(true); }} />
          <Popconfirm title="删除？" onConfirm={async () => { await semanticApi.relations.remove(r.id); load(); }}>
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ];
  return (
    <>
      <Button icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); form.setFieldsValue({ join_type: "inner" }); setOpen(true); }} style={{ marginBottom: 12 }}>新增关系</Button>
      <Table rowKey="id" columns={cols} dataSource={items} size="small" pagination={{ pageSize: 10 }} />
      <Modal title={editing ? "编辑关系" : "新增关系"} open={open} onCancel={() => setOpen(false)} onOk={save}>
        <Form form={form} layout="vertical">
          <Form.Item name="from_table" label="From 表" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="to_table" label="To 表" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="join_type" label="Join 类型"><Select options={["inner", "left", "right", "outer"].map((v) => ({ value: v, label: v }))} /></Form.Item>
          <Form.Item name="on_condition" label="ON 条件" rules={[{ required: true }]}><Input placeholder="orders.user_id = users.id" /></Form.Item>
          <Form.Item name="note" label="说明"><Input /></Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function ScopeTab({ dsId }: { dsId: number }) {
  const [items, setItems] = useState<Scope[]>([]);
  const load = () => semanticApi.scopes.list(dsId).then(({ data }) => setItems(data));
  useEffect(() => { load(); }, [dsId]);
  const cols = [
    { title: "场景", dataIndex: "scene" },
    { title: "包含表", dataIndex: "included_tables", render: (a: string[]) => a?.map((x) => <Tag key={x}>{x}</Tag>) },
    { title: "说明", dataIndex: "description" },
    {
      title: "操作", render: (_: any, r: Scope) => (
        <Popconfirm title="删除？" onConfirm={async () => { await semanticApi.scopes.remove(r.id); load(); }}>
          <Button size="small" danger icon={<DeleteOutlined />} />
        </Popconfirm>
      ),
    },
  ];
  return <Table rowKey="id" columns={cols} dataSource={items} size="small" />;
}

function MetricTab({ dsId }: { dsId: number }) {
  const [items, setItems] = useState<Metric[]>([]);
  const load = () => semanticApi.metrics.list(dsId).then(({ data }) => setItems(data));
  useEffect(() => { load(); }, [dsId]);
  const cols = [
    { title: "指标", dataIndex: "name" },
    { title: "表", dataIndex: "owner_table" },
    { title: "公式 SQL", dataIndex: "formula_sql" },
    { title: "标签", dataIndex: "tags", render: (a: string[]) => a?.map((x) => <Tag key={x}>{x}</Tag>) },
    { title: "说明", dataIndex: "description" },
    {
      title: "操作", render: (_: any, r: Metric) => (
        <Popconfirm title="删除？" onConfirm={async () => { await semanticApi.metrics.remove(r.id); load(); }}>
          <Button size="small" danger icon={<DeleteOutlined />} />
        </Popconfirm>
      ),
    },
  ];
  return <Table rowKey="id" columns={cols} dataSource={items} size="small" />;
}

function AnnotationTab({ dsId }: { dsId: number }) {
  const [items, setItems] = useState<Annotation[]>([]);
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const load = () => semanticApi.annotations.list(dsId).then(({ data }) => setItems(data));
  useEffect(() => { load(); }, [dsId]);
  const cols = [
    { title: "表", dataIndex: "table_name" },
    { title: "字段", dataIndex: "column_name" },
    { title: "注释", dataIndex: "comment" },
    {
      title: "操作", render: (_: any, r: Annotation) => (
        <Popconfirm title="删除？" onConfirm={async () => { await semanticApi.annotations.remove(r.id); load(); }}>
          <Button size="small" danger icon={<DeleteOutlined />} />
        </Popconfirm>
      ),
    },
  ];
  return (
    <>
      <Button icon={<PlusOutlined />} onClick={() => { form.resetFields(); setOpen(true); }} style={{ marginBottom: 12 }}>新增注释</Button>
      <Table rowKey="id" columns={cols} dataSource={items} size="small" pagination={{ pageSize: 15 }} />
      <Modal title="新增/更新注释" open={open} onCancel={() => setOpen(false)} onOk={async () => {
        const v = await form.validateFields();
        await semanticApi.annotations.upsert({ ...v, datasource_id: dsId });
        setOpen(false); load();
      }}>
        <Form form={form} layout="vertical">
          <Form.Item name="table_name" label="表名" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="column_name" label="字段名（留空=表注释）"><Input /></Form.Item>
          <Form.Item name="comment" label="注释"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function RagTab({ dsId }: { dsId: number }) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const search = async () => {
    if (!q) return;
    setBusy(true);
    try {
      const { data } = await semanticApi.search(dsId, q, 8);
      setHits(data);
    } finally { setBusy(false); }
  };
  return (
    <>
      <Space style={{ marginBottom: 12 }}>
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="语义检索测试" style={{ width: 360 }} onPressEnter={search} />
        <Button loading={busy} onClick={search}>检索</Button>
        <Divider type="vertical" />
        <Button icon={<ReloadOutlined />} onClick={async () => {
          const { data } = await semanticApi.reindex(dsId);
          message.success(`已重建索引（${data.total} 条）`);
        }}>重建索引</Button>
      </Space>
      <Table
        rowKey="key"
        size="small"
        dataSource={hits}
        pagination={{ pageSize: 10 }}
        columns={[
          { title: "类型", dataIndex: "kind", render: (v: string) => <Tag color="blue">{v}</Tag> },
          { title: "Key", dataIndex: "key" },
          { title: "相似度", dataIndex: "similarity", render: (v: number) => v.toFixed(3) },
          { title: "内容", dataIndex: "content" },
        ]}
      />
    </>
  );
}
