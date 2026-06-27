import { Typography, Button, Space, Tooltip, message } from "antd";
import { CopyOutlined } from "@ant-design/icons";

export default function SqlBlock({ sql }: { sql: string }) {
  if (!sql) return null;
  return (
    <div
      style={{
        background: "#0b1021",
        color: "#e6e6e6",
        padding: "10px 12px",
        borderRadius: 6,
        fontFamily: "JetBrains Mono, Menlo, monospace",
        fontSize: 13,
        whiteSpace: "pre-wrap",
        position: "relative",
      }}
    >
      <Space style={{ position: "absolute", right: 8, top: 6 }}>
        <Tooltip title="复制">
          <Button
            size="small"
            type="text"
            icon={<CopyOutlined style={{ color: "#9aa" }} />}
            onClick={() => {
              navigator.clipboard.writeText(sql);
              message.success("已复制");
            }}
          />
        </Tooltip>
      </Space>
      <Typography.Text style={{ color: "#9be38b", fontFamily: "inherit" }}>{sql}</Typography.Text>
    </div>
  );
}
