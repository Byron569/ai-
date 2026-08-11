import { useState, useEffect, useCallback, useRef } from 'react';
import { Row, Col } from 'antd';
import VideoPlayer from './VideoPlayer';
import { useWebSocket } from '../hooks/useWebSocket';
import { fetchCameras, CameraInfo } from '../api/cameras';

export default function VideoGrid() {
  const [cameras, setCameras] = useState<CameraInfo[]>([]);

  useEffect(() => {
    fetchCameras().then(res => setCameras(res.data.items));
    const interval = setInterval(() => {
      fetchCameras().then(res => setCameras(res.data.items));
    }, 5000);
    return () => clearInterval(interval);
  }, []);

  const runningCameras = cameras.filter(c => c.status === 'running');

  if (runningCameras.length === 0) {
    return (
      <div style={{ textAlign: 'center', padding: 80, color: '#999' }}>
        暂无运行中的摄像头，请在系统设置中启动
      </div>
    );
  }

  return (
    <Row gutter={[12, 12]}>
      {runningCameras.map(cam => (
        <Col
          key={cam.id}
          span={runningCameras.length <= 1 ? 24 : runningCameras.length <= 4 ? 12 : 8}
        >
          <CameraStreamWrapper cameraId={cam.id} title={cam.name || cam.id} />
        </Col>
      ))}
    </Row>
  );
}

function CameraStreamWrapper({ cameraId, title }: { cameraId: string; title: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const imgRef = useRef<HTMLImageElement>(new Image());
  const detectionsRef = useRef<any[]>([]);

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
        for (const d of detectionsRef.current) {
          const [x, y, w, h] = d.bbox;
          const isIdentified = d.identity !== 'Unknown';
          ctx.strokeStyle = isIdentified ? '#52c41a' : '#faad14';
          ctx.lineWidth = 2;
          ctx.strokeRect(x, y, w, h);
          ctx.fillStyle = isIdentified ? '#52c41a' : '#faad14';
          ctx.font = '14px sans-serif';
          const label = `${d.identity} ${(d.confidence * 100).toFixed(0)}%`;
          ctx.fillText(label, x, y - 4);
        }
      };
      img.src = `data:image/jpeg;base64,${data.data}`;
    } else if (data.type === 'detections') {
      detectionsRef.current = data.persons || [];
    }
  }, []);

  useWebSocket(cameraId, handleMessage);

  return (
    <div style={{ background: '#000', borderRadius: 8, overflow: 'hidden' }}>
      <div style={{ color: '#fff', padding: '4px 12px', fontSize: 14, background: '#001529' }}>{title}</div>
      <canvas ref={canvasRef} style={{ width: '100%', display: 'block' }} />
    </div>
  );
}
