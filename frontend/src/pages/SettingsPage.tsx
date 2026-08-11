import { Card, Row, Col, Statistic, Button } from 'antd';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchSystemStatus } from '../api/system';
import { fetchCameras, startCamera, stopCamera, CameraInfo } from '../api/cameras';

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

  const startMutation = useMutation({
    mutationFn: startCamera,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['cameras'] }),
  });
  const stopMutation = useMutation({
    mutationFn: stopCamera,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['cameras'] }),
  });

  return (
    <div>
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Card><Statistic title="CPU" value={status?.cpu_percent ?? 0} suffix="%" precision={1} /></Card>
        </Col>
        <Col span={6}>
          <Card><Statistic title="RAM" value={status?.memory_percent ?? 0} suffix="%" precision={1} /></Card>
        </Col>
        <Col span={6}>
          <Card><Statistic title="GPU" value={status?.gpu_utilization ?? '-'}
            suffix={status?.gpu_utilization != null ? '%' : ''} /></Card>
        </Col>
        <Col span={6}>
          <Card><Statistic title="活跃摄像头"
            value={`${status?.active_camera_count ?? 0}/${status?.camera_count ?? 0}`} /></Card>
        </Col>
      </Row>

      <Card title="摄像头管理">
        {(cameras || []).map((cam: CameraInfo) => (
          <Row key={cam.id} style={{ marginBottom: 12, alignItems: 'center' }}>
            <Col span={8}>{cam.name || cam.id} ({cam.source})</Col>
            <Col span={4}>{cam.width}x{cam.height}</Col>
            <Col span={4}>
              <span style={{ color: cam.status === 'running' ? '#52c41a' : '#999' }}>{cam.status}</span>
            </Col>
            <Col span={8}>
              {cam.status === 'running' ? (
                <Button danger onClick={() => stopMutation.mutate(cam.id)}>停止</Button>
              ) : (
                <Button type="primary" onClick={() => startMutation.mutate(cam.id)}>启动</Button>
              )}
            </Col>
          </Row>
        ))}
      </Card>
    </div>
  );
}
