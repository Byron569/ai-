import { useState, useEffect, useCallback, useRef } from 'react';
import { Row, Col, Card, Tag, Empty } from 'antd';
import { CameraOutlined, WifiOutlined } from '@ant-design/icons';
import { useWebSocket } from '../hooks/useWebSocket';
import { fetchCameras, CameraInfo } from '../api/cameras';
import AlertBanner from '../components/AlertBanner';

export default function MonitorPage() {
  const [cameras, setCameras] = useState<CameraInfo[]>([]);

  useEffect(() => {
    fetchCameras().then(res => setCameras(res.data.items));
    const interval = setInterval(() => {
      fetchCameras().then(res => setCameras(res.data.items));
    }, 5000);
    return () => clearInterval(interval);
  }, []);

  const enabledCameras = cameras.filter(c => c.enabled);

  if (enabledCameras.length === 0) {
    return (
      <>
        <AlertBanner />
        <Card bordered={false} style={{ borderRadius: 8, textAlign: 'center', padding: 60 }}>
          <Empty
            image={<CameraOutlined style={{ fontSize: 64, color: '#bbb' }} />}
            description={
              <span style={{ color: '#999', fontSize: 16 }}>
                暂无启用的摄像头<br />
                <span style={{ fontSize: 13 }}>请前往 <strong>系统设置</strong> 启用摄像头</span>
              </span>
            }
          />
        </Card>
      </>
    );
  }

  const cols = enabledCameras.length === 1 ? 24 : enabledCameras.length <= 2 ? 12 : enabledCameras.length <= 4 ? 12 : 8;

  return (
    <>
      <AlertBanner />
      <Row gutter={[12, 12]}>
      {enabledCameras.map(cam => (
        <Col key={cam.id} span={cols}>
          <CameraCell cameraId={cam.id} title={cam.name || cam.id} profile={cam.profile} />
        </Col>
      ))}
    </Row>
    </>
  );
}

function CameraCell({ cameraId, title, profile }: { cameraId: string; title: string; profile: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const imgRef = useRef<HTMLImageElement>(new Image());

  const handleMessage = useCallback((data: any) => {
    if (data.type === 'frame') {
      const img = imgRef.current;
      img.onload = () => {
        const canvas = canvasRef.current;
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        if (!ctx) return;
        canvas.width = img.width;
        canvas.height = img.height;
        ctx.drawImage(img, 0, 0);
      };
      img.src = `data:image/jpeg;base64,${data.data}`;
    }
  }, []);

  useWebSocket(cameraId, handleMessage);

  return (
    <Card
      bordered={false}
      style={{ borderRadius: 8, overflow: 'hidden' }}
      bodyStyle={{ padding: 0 }}
      title={
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <span>
            <WifiOutlined style={{ color: '#52c41a', marginRight: 8 }} />
            <strong>{title}</strong>
          </span>
          <Tag color="processing">{profile}</Tag>
        </div>
      }
    >
      <div style={{ background: '#1a1a2e', position: 'relative', aspectRatio: '4/3' }}>
        <canvas
          ref={canvasRef}
          style={{ width: '100%', height: '100%', display: 'block' }}
        />
        {/* No-stream 占位覆盖层 */}
        <div
          style={{
            position: 'absolute',
            inset: 0,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#555',
            pointerEvents: 'none',
          }}
        >
          <CameraOutlined style={{ fontSize: 40, opacity: 0.5 }} />
          <span style={{ marginTop: 8, fontSize: 13, opacity: 0.6 }}>等待视频流...</span>
        </div>
      </div>
    </Card>
  );
}
