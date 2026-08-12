import { Outlet, useNavigate, useLocation } from 'react-router-dom';
import { Layout, Menu, Typography } from 'antd';
import {
  VideoCameraOutlined,
  UserOutlined,
  FileTextOutlined,
  SettingOutlined,
  DashboardOutlined,
} from '@ant-design/icons';

const { Sider, Content, Header } = Layout;
const { Text } = Typography;

const menuItems = [
  { key: '/monitor', icon: <VideoCameraOutlined />, label: '实时监控' },
  { key: '/faces', icon: <UserOutlined />, label: '人脸库' },
  { key: '/events', icon: <FileTextOutlined />, label: '事件记录' },
  { key: '/settings', icon: <SettingOutlined />, label: '系统设置' },
];

export default function AppLayout() {
  const navigate = useNavigate();
  const location = useLocation();

  const getPageTitle = () => {
    const item = menuItems.find(m => m.key === location.pathname);
    return item ? item.label : '';
  };

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider
        theme="dark"
        width={220}
        style={{
          boxShadow: '2px 0 8px rgba(0,0,0,0.15)',
          zIndex: 10,
        }}
      >
        <div
          style={{
            height: 64,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 10,
            borderBottom: '1px solid rgba(255,255,255,0.1)',
          }}
        >
          <DashboardOutlined style={{ fontSize: 24, color: '#1677ff' }} />
          <Text strong style={{ color: '#fff', fontSize: 18, letterSpacing: 1 }}>
            AI Monitor
          </Text>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
          style={{ marginTop: 8 }}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            background: '#fff',
            padding: '0 24px',
            height: 48,
            lineHeight: '48px',
            borderBottom: '1px solid #f0f0f0',
            display: 'flex',
            alignItems: 'center',
          }}
        >
          <Text strong style={{ fontSize: 16, color: '#1a1a1a' }}>
            {getPageTitle()}
          </Text>
        </Header>
        <Content
          style={{
            padding: 24,
            background: '#f0f2f5',
            minHeight: 'calc(100vh - 48px)',
          }}
        >
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
