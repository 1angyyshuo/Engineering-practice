import { useEffect, useState } from "react";
import {
  Table, Button, Modal, Form, Input, InputNumber, Select, Space, Tag,
  message, Drawer, Switch, Card, Empty,
} from "antd";
import {
  PlusOutlined, EditOutlined, DeleteOutlined, ApiOutlined, EyeOutlined,
} from "@ant-design/icons";
import { datasourceApi } from "../api/datasources";
import type { DataSource, TreeNode, TableSchema } from "../types";
import ObjectTree from "../components/ObjectTree";
import ResultTable from "../components/ResultTable";

export default function Datasources() {
  const [items, setItems] = useState<DataSource[]>([]);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<DataSource | null>(null);
  const [form] = Form.useForm();
  const [tree, setTree] = useState<TreeNode | null>(null);
  const [treeOpen, setTreeOpen] = useState<number | null>(null);
  const [schema, setSchema] = useState<TableSchema | null>(null);
  const [schemaOpen, setSchemaOpen] = useState(false);

  const load = () => datasourceApi.list().then(({ data }) => setItems(data));
  useEffect(() => { load(); }, []);

  const openNew = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ type: "sqlite", read_only: true, port: 3306 });
    setOpen(true);
  };

  const openEdit = (ds: DataSource) => {
    setEditing(ds);
    form.setFieldsValue({ ...ds, password: "" });
    setOpen(true);
  };

  const submit = async () => {
    const v = await form.validateFields();
    if (editing) {
      await datasourceApi.update(editing.id, v);
      message.success("已更新");
    } else {
      await datasourceApi.create(v);
      message.success("已创建");
    }
    setOpen(false);
    load();
  };

  const test = async (ds?: DataSource) => {
    if (ds) {
      const { data } = await datasourceApi.testById(ds.id);
      data.ok ? message.success(data.message) : message.error(data.message);
    } else {
      const v = await form.validateFields();
      const { data } = await datasourceApi.test(v);
      data.ok ? message.success(data.message) : message.error(data.message);
    }
  };

  const remove = async (ds: DataSource) => {
    await datasourceApi.remove(ds.id);
    message.success("已删除");
    load();
  };

  const viewTree = async (ds: DataSource) => {
    const { data } = await datasourceApi.tree(ds.id);
    setTree(data);
    setTreeOpen(ds.id);
  };

  const viewSchema = async (dsId: number, table: string, schema?: string) => {
    const { data } = await datasourceApi.schema(dsId, table, schema);
    setSchema(data);
    setSchemaOpen(true);
  };

  const columns = [
    { title: "ID", dataIndex: "id", width: 60 },
    { title: "名称", dataIndex: "name" },
    {
      title: "类型", dataIndex: "type", render: (t: string) => <Tag color="blue">{t}</Tag>,
    },
    {
      title: "连接", render: (_: any, r: DataSource) => (
        <span style={{ fontSize: 12 }}>
          {r.type === "sqlite" ? r.file_path : `${r.host}:${r.port}/${r.db_name}`}
        </span>
      ),
    },
    { title: "只读", dataIndex: "read_only", render: (v: boolean) => (v ? <Tag color="green">只读</Tag> : <Tag color="orange">可写</Tag>) },
    {
      title: "操作", render: (_: any, r: DataSource) => (
        <Space>
          <Button size="small" icon={<ApiOutlined />} onClick={() => test(r)}>测试</Button>
          <Button size="small" icon={<EyeOutlined />} onClick={() => viewTree(r)}>浏览</Button>
          <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(r)} />
          <Button size="small" danger icon={<DeleteOutlined />} onClick={() => remove(r)} />
        </Space>
      ),
    },
  ];

  return (
    <Card title="数据源管理" extra={<Button type="primary" icon={<PlusOutlined />} onClick={openNew}>新增</Button>}>
      <Table rowKey="id" columns={columns} dataSource={items} pagination={false} />
      {!items.length && <Empty style={{ marginTop: 24 }} description="还没有数据源，点击「新增」添加一个" />}

      <Modal
        title={editing ? "编辑数据源" : "新增数据源"}
        open={open}
        onCancel={() => setOpen(false)}
        footer={[
          <Button key="test" icon={<ApiOutlined />} onClick={() => test()}>测试连接</Button>,
          <Button key="c" onClick={() => setOpen(false)}>取消</Button>,
          <Button key="ok" type="primary" onClick={submit}>保存</Button>,
        ]}
        width={520}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="type" label="类型" rules={[{ required: true }]}>
            <Select options={[{ value: "sqlite", label: "SQLite" }, { value: "mysql", label: "MySQL" }, { value: "postgresql", label: "PostgreSQL" }]} />
          </Form.Item>
          <Form.Item noStyle shouldUpdate={(a, b) => a.type !== b.type}>
            {({ getFieldValue }) =>
              getFieldValue("type") === "sqlite" ? (
                <Form.Item name="file_path" label="数据库文件路径"><Input placeholder="/path/to/db.sqlite" /></Form.Item>
              ) : (
                <>
                  <Space wrap>
                    <Form.Item name="host" label="Host"><Input /></Form.Item>
                    <Form.Item name="port" label="Port"><InputNumber /></Form.Item>
                    <Form.Item name="db_name" label="数据库"><Input /></Form.Item>
                  </Space>
                  <Space wrap>
                    <Form.Item name="username" label="用户名"><Input /></Form.Item>
                    <Form.Item name="password" label="密码"><Input.Password /></Form.Item>
                  </Space>
                </>
              )
            }
          </Form.Item>
          <Form.Item name="description" label="描述"><Input /></Form.Item>
          <Form.Item name="read_only" label="只读模式" valuePropName="checked"><Switch /></Form.Item>
        </Form>
      </Modal>

      <Drawer
        title="对象浏览"
        open={treeOpen !== null}
        onClose={() => setTreeOpen(null)}
        width={420}
      >
        {tree && treeOpen !== null && (
          <ObjectTree root={tree} onSelectTable={(name, schema) => viewSchema(treeOpen, name, schema)} />
        )}
      </Drawer>

      <Modal title="表结构" open={schemaOpen} onCancel={() => setSchemaOpen(false)} footer={null} width={720}>
        {schema && (
          <>
            <Tag color="blue">{schema.full_name}</Tag>
            {schema.comment && <Tag>{schema.comment}</Tag>}
            <div style={{ marginTop: 12 }}>
              <ResultTable
                columns={[
                  { name: "name" }, { name: "type" }, { name: "pk", type: "string" },
                  { name: "nullable" }, { name: "comment" },
                ]}
                rows={schema.columns.map((c) => [c.name, c.type, c.primary_key ? "PK" : "", c.nullable ? "" : "NOT NULL", c.comment])}
              />
            </div>
          </>
        )}
      </Modal>
    </Card>
  );
}
