import { useEffect, useState } from "react";
import {
  Card, Table, Button, Modal, Form, Input, Select, Space, Tag, Popconfirm,
  message, Statistic, Row, Col, Drawer,
} from "antd";
import { PlusOutlined, EditOutlined, DeleteOutlined, PlayCircleOutlined } from "@ant-design/icons";
import { datasourceApi } from "../api/datasources";
import { evalApi } from "../api/eval";
import type { DataSource, EvalCase, EvalResult } from "../types";
import SqlBlock from "../components/SqlBlock";

export default function Eval() {
  const [datasources, setDatasources] = useState<DataSource[]>([]);
  const [dsId, setDsId] = useState<number | undefined>();
  const [cases, setCases] = useState<EvalCase[]>([]);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<EvalCase | null>(null);
  const [form] = Form.useForm();
  const [result, setResult] = useState<EvalResult | null>(null);
  const [running, setRunning] = useState(false);
  const [detail, setDetail] = useState<EvalResult["results"][number] | null>(null);

  useEffect(() => {
    datasourceApi.list().then(({ data }) => {
      setDatasources(data);
      if (data.length) setDsId(data[0].id);
    });
  }, []);

  const load = () => {
    if (dsId) evalApi.listCases(dsId).then(({ data }) => setCases(data));
  };
  useEffect(load, [dsId]);

  const save = async () => {
    const v = await form.validateFields();
    v.tags = typeof v.tags === "string" ? (v.tags || "").split(/[,，]/).filter(Boolean) : v.tags;
    if (editing) await evalApi.updateCase(editing.id, { ...v, datasource_id: dsId! });
    else await evalApi.createCase({ ...v, datasource_id: dsId! });
    setOpen(false); message.success("已保存"); load();
  };

  const run = async () => {
    setRunning(true);
    try {
      const { data } = await evalApi.run(dsId);
      setResult(data);
      message.success(`准确率 ${(data.accuracy * 100).toFixed(1)}% (${data.passed}/${data.total})`);
    } finally { setRunning(false); }
  };

  const cols = [
    { title: "ID", dataIndex: "id", width: 60 },
    { title: "问题", dataIndex: "question" },
    { title: "Gold SQL", dataIndex: "gold_sql", ellipsis: true, render: (s: string) => <code>{s}</code> },
    { title: "标签", dataIndex: "tags", render: (a: string[]) => a?.map((x) => <Tag key={x}>{x}</Tag>) },
    {
      title: "操作", render: (_: any, r: EvalCase) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditing(r); form.setFieldsValue({ ...r, tags: r.tags?.join(", ") }); setOpen(true); }} />
          <Popconfirm title="删除？" onConfirm={async () => { await evalApi.removeCase(r.id); load(); }}>
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <Card
      title="评测"
      extra={
        <Space>
          <Select style={{ width: 220 }} value={dsId} onChange={setDsId} options={datasources.map((d) => ({ value: d.id, label: d.name }))} />
          <Button type="primary" icon={<PlayCircleOutlined />} loading={running} onClick={run}>跑准确率</Button>
          <Button icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setOpen(true); }}>新增用例</Button>
        </Space>
      }
    >
      {result && (
        <Row gutter={16} style={{ marginBottom: 16 }}>
          <Col span={6}><Statistic title="准确率" value={(result.accuracy * 100).toFixed(1)} suffix="%" /></Col>
          <Col span={6}><Statistic title="通过" value={result.passed} suffix={`/ ${result.total}`} /></Col>
        </Row>
      )}
      {result && (
        <Table
          rowKey="case_id"
          size="small"
          dataSource={result.results}
          pagination={false}
          style={{ marginBottom: 16 }}
          columns={[
            { title: "问题", dataIndex: "question" },
            { title: "结果", dataIndex: "match", render: (v: boolean) => (v ? <Tag color="green">通过</Tag> : <Tag color="red">失败</Tag>) },
            { title: "原因", dataIndex: "reason" },
            { title: "详情", render: (_: any, r: any) => <Button size="small" onClick={() => setDetail(r)}>查看</Button> },
          ]}
        />
      )}
      <Table rowKey="id" columns={cols} dataSource={cases} size="small" pagination={{ pageSize: 10 }} />

      <Modal title={editing ? "编辑用例" : "新增用例"} open={open} onCancel={() => setOpen(false)} onOk={save} width={600}>
        <Form form={form} layout="vertical">
          <Form.Item name="question" label="问题" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="gold_sql" label="Gold SQL" rules={[{ required: true }]}><Input.TextArea rows={4} /></Form.Item>
          <Form.Item name="tags" label="标签（逗号分隔）"><Input /></Form.Item>
        </Form>
      </Modal>

      <Drawer title="用例对比" open={!!detail} onClose={() => setDetail(null)} width={640}>
        {detail && (
          <Space direction="vertical" style={{ width: "100%" }}>
            <div><strong>问题：</strong>{detail.question}</div>
            <div><strong>状态：</strong>{detail.match ? "通过" : "失败"}（{detail.reason}）</div>
            <div><strong>Gold SQL</strong></div>
            <SqlBlock sql={detail.gold_sql} />
            <div><strong>预测 SQL</strong></div>
            <SqlBlock sql={detail.pred_sql} />
          </Space>
        )}
      </Drawer>
    </Card>
  );
}
