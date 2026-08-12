import { Card, Row, Col, Statistic, Switch, Select, message, Tag, Space, Divider, Progress } from 'antd';
import {
  ThunderboltOutlined,
  DashboardOutlined,
  DesktopOutlined,
  ApiOutlined,
  PlayCircleOutlined,
  CameraOutlined,
} from '@ant-design/icons';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchSystemStatus } from '../api/system';
import { fetchCameras, startCamera, stopCamera, updateCamera, CameraInfo } from '../api/cameras';

const profileOptions = [
  { value: 'edge_minimal', label: 'Edge Minimal' },
  { value: 'balanced', label: 'Balanced' },
  { value: 'desktop', label: 'Desktop' },
];

const profileMeta: Record<string, { color: string; device: string; desc: string }> = {
  desktop: { color: '#1677ff', device: 'CUDA GPU', desc: '640px / ByteTrack / 高性能工作站' },
  balanced: { color: '#fa8c16', device: 'CPU ONNX', desc: '416px / IoUTracker / 均衡模式' },
  edge_minimal: { color: '#52c41a', device: 'CPU NCNN', desc: '320px / IoUTracker / 边缘设备' },
};

export default function SettingsPage() {
  const queryClient = useQueryClient();

  const { data: status } = useQuery({
    queryKey: ['systemStatus'],
    queryFn: () => fetchSystemStatus().then(r => r.data),
    refetchInterval: 5000,
  });

  const { data: cameras } = useQuery({
    queryKey: ['cameras'],
    queryFn: () => fetchCameras().then(r => r.data.items),
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) =>
      enabled ? startCamera(id) : stopCamera(id),
    onSuccess: (_, vars) => {
      message.success(`摄像头 ${vars.id} ${vars.enabled ? '已启用' : '已停用'}`);
      queryClient.invalidateQueries({ queryKey: ['cameras'] });
    },
    onError: (err: any) => message.error(err?.response?.data?.detail || '操作失败'),
  });

  const profileMutation = useMutation({
    mutationFn: ({ id, profile }: { id: string; profile: string }) => updateCamera(id, { profile }),
    onSuccess: () => {
      message.success('推理配置已更新');
      queryClient.invalidateQueries({ queryKey: ['cameras'] });
    },
    onError: (err: any) => message.error(err?.response?.data?.detail || '更新失败'),
  });

  const activeCount = cameras?.filter(c => c.enabled).length ?? 0;
  const totalCount = cameras?.length ?? 0;

  return (
    <div>
      {/* ── 系统资源卡片 ── */}
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col xs={24} sm={12} lg={6}>
          <Card bordered={false} style={{ borderRadius: 8, height: '100%' }}>
            <Space align="start">
              <ThunderboltOutlined style={{ fontSize: 28, color: '#1677ff', marginTop: 4 }} />
              <div>
                <div style={{ color: '#888', fontSize: 13 }}>CPU 使用率</div>
                <div style={{ fontSize: 28, fontWeight: 700 }}>{status?.cpu_percent ?? 0}%</div>
                <Progress percent={status?.cpu_percent ?? 0} showInfo={false} size="small" strokeColor="#1677ff" />
              </div>
            </Space>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card bordered={false} style={{ borderRadius: 8, height: '100%' }}>
            <Space align="start">
              <DashboardOutlined style={{ fontSize: 28, color: '#52c41a', marginTop: 4 }} />
              <div>
                <div style={{ color: '#888', fontSize: 13 }}>内存使用率</div>
                <div style={{ fontSize: 28, fontWeight: 700 }}>{status?.memory_percent ?? 0}%</div>
                <Progress percent={status?.memory_percent ?? 0} showInfo={false} size="small" strokeColor="#52c41a" />
              </div>
            </Space>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card bordered={false} style={{ borderRadius: 8, height: '100%' }}>
            <Space align="start">
              <DesktopOutlined style={{ fontSize: 28, color: '#722ed1', marginTop: 4 }} />
              <div>
                <div style={{ color: '#888', fontSize: 13 }}>GPU {status?.gpu_name ? '· ' + status.gpu_name : ''}</div>
                <div style={{ fontSize: 28, fontWeight: 700 }}>
                  {status?.gpu_utilization != null ? `${status.gpu_utilization}%` : 'N/A'}
                </div>
                {status?.gpu_memory_percent != null ? (
                  <Progress percent={Math.round(status.gpu_memory_percent)} showInfo={false} size="small" strokeColor="#722ed1" />
                ) : (
                  <div style={{ height: 8 }} />
                )}
              </div>
            </Space>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card bordered={false} style={{ borderRadius: 8, height: '100%' }}>
            <Space align="start">
              <ApiOutlined style={{ fontSize: 28, color: '#fa8c16', marginTop: 4 }} />
              <div>
                <div style={{ color: '#888', fontSize: 13 }}>活跃摄像头</div>
                <div style={{ fontSize: 28, fontWeight: 700 }}>
                  {activeCount} <span style={{ fontSize: 16, color: '#aaa' }}>/ {totalCount}</span>
                </div>
                <div style={{ height: 8 }} />
                <Tag color={activeCount > 0 ? 'green' : 'default'}>{activeCount > 0 ? '运行中' : '无活跃'}</Tag>
              </div>
            </Space>
          </Card>
        </Col>
      </Row>

      {/* ── 摄像头配置卡片 ── */}
      <div style={{ marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
        <CameraOutlined style={{ fontSize: 20, color: '#1677ff' }} />
        <span style={{ fontSize: 18, fontWeight: 600 }}>摄像头配置</span>
        <Tag color="blue">{totalCount} 台设备</Tag>
      </div>

      <Row gutter={[16, 16]}>
        {(cameras || []).map(cam => {
          const meta = profileMeta[cam.profile] || profileMeta.desktop;
          return (
            <Col key={cam.id} xs={24} sm={12} lg={8}>
              <Card
                bordered={false}
                style={{ borderRadius: 8, height: '100%' }}
                title={
                  <Space>
                    <Switch
                      checked={cam.enabled}
                      loading={toggleMutation.isPending}
                      onChange={(checked) => toggleMutation.mutate({ id: cam.id, enabled: checked })}
                      size="small"
                    />
                    <span style={{ fontWeight: 600 }}>{cam.name || cam.id}</span>
                    <Tag color={cam.enabled ? 'success' : 'default'} style={{ fontSize: 11 }}>
                      {cam.enabled ? 'ON' : 'OFF'}
                    </Tag>
                  </Space>
                }
              >
                <Row gutter={[12, 12]}>
                  <Col span={12}>
                    <div style={{ color: '#888', fontSize: 12 }}>信号源</div>
                    <code style={{ fontSize: 13 }}>{cam.source}</code>
                  </Col>
                  <Col span={12}>
                    <div style={{ color: '#888', fontSize: 12 }}>分辨率</div>
                    <div style={{ fontSize: 13 }}>
                      {cam.width} × {cam.height}
                    </div>
                  </Col>
                  <Col span={24}>
                    <Divider style={{ margin: '8px 0' }} />
                    <div style={{ color: '#888', fontSize: 12, marginBottom: 4 }}>推理配置</div>
                    <Select
                      size="small"
                      value={cam.profile}
                      style={{ width: '100%' }}
                      options={profileOptions}
                      onChange={(profile) => profileMutation.mutate({ id: cam.id, profile })}
                    />
                  </Col>
                  <Col span={24}>
                    <div style={{ marginTop: 4 }}>
                      <Tag color={meta.color} style={{ borderRadius: 4 }}>
                        <PlayCircleOutlined /> {meta.device}
                      </Tag>
                      <span style={{ fontSize: 12, color: '#999', marginLeft: 8 }}>{meta.desc}</span>
                    </div>
                  </Col>
                </Row>
              </Card>
            </Col>
          );
        })}
      </Row>
    </div>
  );
}
