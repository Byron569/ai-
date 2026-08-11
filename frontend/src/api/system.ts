import client from './client';

export interface SystemStatus {
  cpu_percent: number;
  memory_percent: number;
  gpu_name: string | null;
  gpu_utilization: number | null;
  gpu_memory_percent: number | null;
  camera_count: number;
  active_camera_count: number;
}

export const fetchSystemStatus = () => client.get<SystemStatus>('/system/status');
