import { useRef, useEffect, useCallback } from 'react';
import { Card } from 'antd';

interface Detection {
  track_id: number;
  bbox: number[];
  identity: string;
  confidence: number;
}

interface VideoPlayerProps {
  cameraId: string;
  title: string;
}

export default function VideoPlayer({ cameraId, title }: VideoPlayerProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const ctxRef = useRef<CanvasRenderingContext2D | null>(null);
  const imgRef = useRef<HTMLImageElement>(new Image());
  const detectionsRef = useRef<Detection[]>([]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (canvas) {
      ctxRef.current = canvas.getContext('2d');
    }
    const img = imgRef.current;
    img.onload = () => {
      const ctx = ctxRef.current;
      const c = canvas;
      if (!ctx || !c) return;
      c.width = img.width;
      c.height = img.height;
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
  }, []);

  return (
    <Card title={title} size="small" style={{ height: '100%' }}>
      <canvas
        ref={canvasRef}
        style={{ width: '100%', background: '#000' }}
      />
    </Card>
  );
}

// Export handler for external frame/detection feeding
export type VideoPlayerHandle = {
  setFrame: (base64: string) => void;
  setDetections: (detections: Detection[]) => void;
};
