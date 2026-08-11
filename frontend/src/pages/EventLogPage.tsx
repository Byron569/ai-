import { useState } from 'react';
import { Table, Tag, Select, Button, Space, message } from 'antd';
import { CheckCircleOutlined } from '@ant-design/icons';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchEvents, acknowledgeEvent, EventItem } from '../api/events';
import dayjs from 'dayjs';

const eventColors: Record<string, string> = {
  fall_detected: 'red',
  fall_potential: 'orange',
  recognition: 'blue',
  loitering: 'purple',
};

export default function EventLogPage() {
  const [page, setPage] = useState(1);
  const [typeFilter, setTypeFilter] = useState<string | undefined>();
  const [ackFilter, setAckFilter] = useState<boolean | undefined>(false);
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['events', page, typeFilter, ackFilter],
    queryFn: () => fetchEvents({ page, event_type: typeFilter, acknowledged: ackFilter }),
  });

  const ackMutation = useMutation({
    mutationFn: acknowledgeEvent,
    onSuccess: () => {
      message.success('已确认');
      queryClient.invalidateQueries({ queryKey: ['events'] });
    },
  });

  const columns = [
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => dayjs(v).format('MM-DD HH:mm:ss'),
    },
    {
      title: '类型', dataIndex: 'event_type', key: 'event_type',
      render: (v: string) => <Tag color={eventColors[v] || 'default'}>{v}</Tag>,
    },
    { title: '摄像头', dataIndex: 'camera_id', key: 'camera_id' },
    { title: '人员', dataIndex: 'identity_name', key: 'identity_name' },
    {
      title: '置信度', dataIndex: 'confidence', key: 'confidence',
      render: (v: number) => v > 0 ? `${(v * 100).toFixed(0)}%` : '-',
    },
    {
      title: '状态', dataIndex: 'acknowledged', key: 'acknowledged',
      render: (v: boolean) => v ? <Tag color="green">已确认</Tag> : <Tag color="red">未确认</Tag>,
    },
    {
      title: '操作', key: 'actions',
      render: (_: unknown, record: EventItem) =>
        !record.acknowledged && (
          <Button size="small" icon={<CheckCircleOutlined />}
            onClick={() => ackMutation.mutate(record.id)}>确认</Button>
        ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Select placeholder="事件类型" allowClear style={{ width: 150 }}
          value={typeFilter} onChange={setTypeFilter}
          options={[
            { value: 'fall_detected', label: '摔倒检测' },
            { value: 'recognition', label: '人脸识别' },
            { value: 'loitering', label: '徘徊' },
          ]}
        />
        <Select placeholder="确认状态" style={{ width: 120 }}
          value={ackFilter} onChange={setAckFilter}
          options={[
            { value: false, label: '未确认' },
            { value: true, label: '已确认' },
          ]}
        />
      </Space>
      <Table
        rowKey="id"
        columns={columns}
        dataSource={data?.data.items || []}
        loading={isLoading}
        pagination={{ current: page, total: data?.data.total || 0, onChange: setPage }}
      />
    </div>
  );
}
