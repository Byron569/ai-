import client from './client';

export interface EventItem {
  id: number;
  event_type: string;
  camera_id: string;
  track_id: number | null;
  identity_name: string | null;
  confidence: number;
  payload: Record<string, unknown>;
  snapshot_path: string | null;
  acknowledged: boolean;
  created_at: string;
}

export const fetchEvents = (params: Record<string, unknown>) =>
  client.get<{ items: EventItem[]; total: number }>('/events', { params });
export const acknowledgeEvent = (id: number) => client.post(`/events/${id}/acknowledge`);
