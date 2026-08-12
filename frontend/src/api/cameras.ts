import client from './client';

export interface CameraInfo {
  id: string;
  name: string;
  source: string;
  width: number;
  height: number;
  profile: string;
  enabled: boolean;
  status: string;
  fps: number | null;
  detections: number | null;
  uptime_seconds: number | null;
}

export const fetchCameras = () => client.get<{ items: CameraInfo[] }>('/cameras');
export const startCamera = (id: string) => client.post(`/cameras/${id}/start`);
export const stopCamera = (id: string) => client.post(`/cameras/${id}/stop`);
export const updateCamera = (id: string, data: Record<string, unknown>) => client.put(`/cameras/${id}`, data);
