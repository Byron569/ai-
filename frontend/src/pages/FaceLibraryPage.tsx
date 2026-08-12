import { useState } from 'react';
import { Card, Row, Col, Button, Input, Modal, message, Avatar, Tag, Space } from 'antd';
import { PlusOutlined, DeleteOutlined, SearchOutlined, UserOutlined, EditOutlined } from '@ant-design/icons';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchFaces, deleteFace, Identity } from '../api/faces';
import FaceRegisterModal from '../components/FaceRegisterModal';
import FaceEditModal from '../components/FaceEditModal';

const colors = ['#1677ff', '#52c41a', '#fa8c16', '#722ed1', '#eb2f96', '#13c2c2'];

export default function FaceLibraryPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [registerOpen, setRegisterOpen] = useState(false);
  const [editFace, setEditFace] = useState<Identity | null>(null);
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['faces', page, search],
    queryFn: () => fetchFaces(page, search),
  });

  const deleteMutation = useMutation({
    mutationFn: deleteFace,
    onSuccess: () => {
      message.success('已删除');
      queryClient.invalidateQueries({ queryKey: ['faces'] });
    },
  });

  const faces = data?.data.items || [];
  const total = data?.data.total || 0;

  return (
    <div>
      <div style={{ marginBottom: 20, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Input
            placeholder="搜索姓名"
            prefix={<SearchOutlined />}
            value={search}
            onChange={e => { setSearch(e.target.value); setPage(1); }}
            allowClear
            style={{ width: 260 }}
          />
          <Tag color="blue">{total} 人</Tag>
        </div>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setRegisterOpen(true)} size="large">
          注册新人脸
        </Button>
      </div>

      {faces.length === 0 && !isLoading ? (
        <Card bordered={false} style={{ borderRadius: 8, textAlign: 'center', padding: 60 }}>
          <UserOutlined style={{ fontSize: 48, color: '#ccc' }} />
          <div style={{ color: '#999', marginTop: 16, fontSize: 15 }}>人脸库为空，点击上方按钮注册</div>
        </Card>
      ) : (
        <Row gutter={[16, 16]}>
          {faces.map((face, i) => (
            <Col key={face.id} xs={24} sm={12} lg={8} xl={6}>
              <Card
                bordered={false}
                hoverable
                style={{ borderRadius: 8 }}
                actions={[
                  <Button
                    key="edit"
                    type="text"
                    icon={<EditOutlined />}
                    onClick={() => setEditFace(face)}
                  />,
                  <Button
                    key="delete"
                    type="text"
                    danger
                    icon={<DeleteOutlined />}
                    onClick={() => {
                      Modal.confirm({
                        title: '确认删除',
                        content: `确定删除 "${face.name}" 吗？该操作不可撤销。`,
                        okButtonProps: { danger: true },
                        onOk: () => deleteMutation.mutate(face.id),
                      });
                    }}
                  />,
                ]}
              >
                <div style={{ textAlign: 'center' }}>
                  <Avatar
                    size={64}
                    icon={<UserOutlined />}
                    style={{ backgroundColor: colors[i % colors.length], marginBottom: 12 }}
                  />
                  <div style={{ fontWeight: 600, fontSize: 16, marginBottom: 4 }}>{face.name}</div>
                  <div style={{ color: '#888', fontSize: 13, marginBottom: 8 }}>
                    注册于 {new Date(face.created_at).toLocaleDateString()}
                  </div>
                  <Space>
                    <Tag color="blue">{face.embedding_count} 个特征</Tag>
                    {face.notes && <Tag>{face.notes}</Tag>}
                  </Space>
                </div>
              </Card>
            </Col>
          ))}
        </Row>
      )}

      <FaceRegisterModal open={registerOpen} onClose={() => setRegisterOpen(false)} />
      <FaceEditModal face={editFace} open={!!editFace} onClose={() => setEditFace(null)} />
    </div>
  );
}
