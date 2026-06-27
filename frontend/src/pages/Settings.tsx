import { useEffect, useState } from "react";
import {
  Card, Table, Button, Modal, Form, Input, Select, Space, Tag, Popconfirm,
  Switch, message, Divider,
} from "antd";
import { PlusOutlined, EditOutlined, DeleteOutlined } from "@ant-design/icons";
import { settingsApi } from "../api/settings";
import type { AiModel } from "../types";

export default function Settings() {
  const [models, setModels] = useState<AiModel[]>([]);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<AiModel | null>(null);
  const [form] = Form.useForm();

  const load = () => settingsApi.listModels().then(({ data }) => setModels(data));
  useEffect(() => { load(); }, []);

  const save = async () => {
    const v = await form.validateFields();
    if (editing) await settingsApi.updateModel(editing.id, v);
    else await settingsApi.createModel(v);
    setOpen(false); message.success("已保存"); load();
  };

  const cols = [
    { title: "名称", dataIndex: "name" },
    { title: "类型", dataIndex: "kind", render: (v: string) => <Tag color={v === "embedding" ? "purple" : "blue"}>{v}</Tag> },
    { title: "模型", dataIndex: "model_name" },
    { title: "Base URL", dataIndex: "base_url", ellipsis: true },
    { title: "默认", dataIndex: "is_default", render: (v: boolean) => (v ? <Tag color="green">默认</Tag> : null) },
    { title: "Mock", dataIndex: "is_mock", render: (v: boolean) => (v ? <Tag color="orange">mock</Tag> : null) },
    {
      title: "操作", render: (_: any, r: AiModel) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditing(r); form.setFieldsValue({ ...r, api_key: "" }); setOpen(true); }} />
          <Popconfirm title="删除？" onConfirm={async () => { await settingsApi.removeModel(r.id); load(); }}>
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <Card title="设置 · 模型配置" extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); form.setFieldsValue({ kind: "text2sql" }); setOpen(true); }}>新增模型</Button>}>
      <p style={{ color: "#888" }}>
        未配置任何「默认且非 mock」的模型时，系统使用内置确定性 Mock（离线、无需外部服务）。
        接入你的自有 text2sql 模型：填好 Base URL / API Key / 模型名（OpenAI 兼容），并设为默认即可生效。
      </p>
      <Table rowKey="id" columns={cols} dataSource={models} size="small" pagination={false} />

      <Divider />
      <ModelHint />

      <Modal title={editing ? "编辑模型" : "新增模型"} open={open} onCancel={() => setOpen(false)} onOk={save} width={560}>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="kind" label="类型" rules={[{ required: true }]}>
            <Select options={[{ value: "text2sql", label: "text2sql (对话/生成)" }, { value: "embedding", label: "embedding (向量)" }]} />
          </Form.Item>
          <Form.Item name="base_url" label="Base URL (OpenAI 兼容)"><Input placeholder="http://127.0.0.1:8000/v1" /></Form.Item>
          <Form.Item name="model_name" label="模型名"><Input placeholder="text2sql" /></Form.Item>
          <Form.Item name="api_key" label="API Key"><Input.Password placeholder="sk-..." /></Form.Item>
          <Space>
            <Form.Item name="is_default" label="设为默认" valuePropName="checked"><Switch /></Form.Item>
            <Form.Item name="is_mock" label="标记为 Mock" valuePropName="checked"><Switch /></Form.Item>
          </Space>
        </Form>
      </Modal>
    </Card>
  );
}

function ModelHint() {
  return (
    <Card size="small" type="inner" title="如何接入自有模型">
      <ol style={{ paddingLeft: 20, margin: 0, color: "#555", lineHeight: 1.9 }}>
        <li>用 vLLM / TGI / FastAPI 把你的 text2sql 模型暴露成 <code>/v1/chat/completions</code> 接口。</li>
        <li>在本页「新增模型」，填 Base URL / API Key / 模型名，类型选 text2sql，开启「设为默认」。</li>
        <li>同样可加一个 embedding 模型（<code>/v1/embeddings</code>），用于语义检索。</li>
        <li>保存后，问数与评测会自动走你的真实模型（不再走 Mock）。</li>
      </ol>
    </Card>
  );
}
