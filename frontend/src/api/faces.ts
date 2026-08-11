import client from './client';

export interface Identity {
  id: string;
  name: string;
  avatar_path: string | null;
  notes: string;
  embedding_count: number;
  created_at: string;
}

export const fetchFaces = (page: number, search: string) =>
  client.get<{ items: Identity[]; total: number }>('/faces', { params: { page, search } });
export const deleteFace = (id: string) => client.delete(`/faces/${id}`);
export const createFace = (formData: FormData) =>
  client.post('/faces', formData, { headers: { 'Content-Type': 'multipart/form-data' } });
