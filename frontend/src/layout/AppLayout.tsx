import { Layout, Menu, Button, Space, Typography } from "antd";
import {
  DatabaseOutlined,
  CodeOutlined,
  MessageOutlined,
  BookOutlined,
  TrophyOutlined,
  SettingOutlined,
  LogoutOutlined,
} from "@ant-design/icons";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../store/auth";

const { Sider, Header, Content } = Layout;
const { Title } = Typography;

const items = [
  { key: "/chat", icon: <MessageOutlined />, label: "问数对话" },
  { key: "/workbench", icon: <CodeOutlined />, label: "SQL 工作台" },
  { key: "/datasources", icon: <DatabaseOutlined />, label: "数据源" },
  { key: "/semantic", icon: <BookOutlined />, label: "语义治理" },
  { key: "/eval", icon: <TrophyOutlined />, label: "评测" },
  { key: "/settings", icon: <SettingOutlined />, label: "设置" },
];

export default function AppLayout() {
  const nav = useNavigate();
  const loc = useLocation();
  const username = useAuth((s) => s.username);
  const logout = useAuth((s) => s.logout);

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider theme="dark" width={208} breakpoint="lg" collapsedWidth={0}>
        <div style={{ padding: "16px 20px", color: "#fff" }}>
          <Title level={4} style={{ color: "#fff", margin: 0 }}>
            LiteQuery
          </Title>
          <div style={{ fontSize: 12, opacity: 0.6 }}>Text2SQL Agent</div>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[loc.pathname]}
          items={items}
          onClick={({ key }) => nav(key)}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            background: "#fff",
            padding: "0 20px",
            display: "flex",
            justifyContent: "flex-end",
            alignItems: "center",
          }}
        >
          <Space>
            <span>{username}</span>
            <Button
              icon={<LogoutOutlined />}
              onClick={() => {
                logout();
                nav("/login");
              }}
            >
              退出
            </Button>
          </Space>
        </Header>
        <Content style={{ padding: 16, background: "#f5f5f5" }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
