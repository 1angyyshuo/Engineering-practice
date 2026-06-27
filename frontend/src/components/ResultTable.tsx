import { Table, Empty } from "antd";

export default function ResultTable({
  columns,
  rows,
  rowKey,
}: {
  columns: { name: string; type?: string }[];
  rows: any[][];
  rowKey?: (row: any[], i: number) => string;
}) {
  if (!columns?.length) return <Empty description="无数据" />;
  const cols = columns.map((c, i) => ({
    title: c.name,
    dataIndex: i,
    key: i,
    ellipsis: true,
    render: (v: any) => (v === null || v === undefined ? "∅" : String(v)),
  }));
  const data = rows.map((r, i) => ({ key: rowKey ? rowKey(r, i) : i, ...r }));
  return (
    <Table
      size="small"
      columns={cols}
      dataSource={data}
      pagination={{ pageSize: 50, size: "small" }}
      scroll={{ x: "max-content" }}
      bordered
    />
  );
}
