import { useState } from 'react';
import { Table, Button, Input, Space, Modal, message } from 'antd';
import { PlusOutlined, DeleteOutlined, SearchOutlined } from '@ant-design/icons';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchFaces, deleteFace, Identity } from '../api/faces';
import FaceRegisterModal from '../components/FaceRegisterModal';

export default function FaceLibraryPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [registerOpen, setRegisterOpen] = useState(false);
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

  const columns = [
    { title: '姓名', dataIndex: 'name', key: 'name' },
    { title: '特征数', dataIndex: 'embedding_count', key: 'embedding_count' },
    {
      title: '注册时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => new Date(v).toLocaleString(),
    },
    {
      title: '操作', key: 'actions',
      render: (_: unknown, record: Identity) => (
        <Button
          danger
          icon={<DeleteOutlined />}
          size="small"
          onClick={() => {
            Modal.confirm({
              title: '确认删除',
              content: `确定删除 "${record.name}" 吗？`,
              onOk: () => deleteMutation.mutate(record.id),
            });
          }}
        />
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Input
          placeholder="搜索姓名"
          prefix={<SearchOutlined />}
          value={search}
          onChange={e => { setSearch(e.target.value); setPage(1); }}
          allowClear
        />
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setRegisterOpen(true)}>
          注册新人脸
        </Button>
      </Space>
      <Table
        rowKey="id"
        columns={columns}
        dataSource={data?.data.items || []}
        loading={isLoading}
        pagination={{
          current: page,
          total: data?.data.total || 0,
          onChange: setPage,
        }}
      />
      <FaceRegisterModal open={registerOpen} onClose={() => setRegisterOpen(false)} />
    </div>
  );
}
