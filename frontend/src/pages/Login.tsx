import { Card, Form, Input, Button, Typography, message } from "antd";
import { useNavigate, useLocation } from "react-router-dom";
import { authApi } from "../api/auth";
import { useAuth } from "../store/auth";

export default function Login() {
  const nav = useNavigate();
  const loc = useLocation();
  const setToken = useAuth((s) => s.setToken);

  const onFinish = async (v: { username: string; password: string }) => {
    try {
      const { data } = await authApi.login(v.username, v.password);
      setToken(data.access_token, data.username);
      const to = (loc.state as any)?.from?.pathname || "/chat";
      nav(to, { replace: true });
    } catch {
      message.error("用户名或密码错误");
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "linear-gradient(135deg,#1668dc,#0b1021)",
      }}
    >
      <Card style={{ width: 360 }}>
        <Typography.Title level={3} style={{ marginBottom: 4 }}>
          LiteQuery
        </Typography.Title>
        <Typography.Text type="secondary">轻量 Text2SQL Agent</Typography.Text>
        <Form layout="vertical" onFinish={onFinish} initialValues={{ username: "admin", password: "admin123" }} style={{ marginTop: 16 }}>
          <Form.Item name="username" label="用户名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true }]}>
            <Input.Password />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            登录
          </Button>
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            默认账号 admin / admin123
          </Typography.Text>
        </Form>
      </Card>
    </div>
  );
}
