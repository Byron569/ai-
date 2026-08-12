import { useState } from 'react';
import { Table, Tag, Select, Button, Space, message, Card, Badge } from 'antd';
import { CheckCircleOutlined, WarningOutlined, UserSwitchOutlined, AlertOutlined, ClockCircleOutlined } from '@ant-design/icons';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchEvents, acknowledgeEvent, EventItem } from '../api/events';
import dayjs from 'dayjs';

const eventMeta: Record<string, { color: string; label: string; icon: React.ReactNode }> = {
  fall_detected: { color: '#ff4d4f', label: '摔倒检测', icon: <WarningOutlined /> },
  fall_potential: { color: '#fa8c16', label: '疑似摔倒', icon: <AlertOutlined /> },
  fall_recovered: { color: '#52c41a', label: '摔倒恢复', icon: <CheckCircleOutlined /> },
  recognition: { color: '#1677ff', label: '人脸识别', icon: <UserSwitchOutlined /> },
  intrusion: { color: '#eb2f96', label: '闯入', icon: <AlertOutlined /> },
  loitering: { color: '#722ed1', label: '徘徊', icon: <ClockCircleOutlined /> },
};

const eventLabels: Record<string, string> = {
  fall_detected: '摔倒检测',
  fall_potential: '疑似摔倒',
  fall_recovered: '摔倒恢复',
  recognition: '人脸识别',
  intrusion: '闯入告警',
  loitering: '徘徊告警',
};

export default function EventLogPage() {
  const [page, setPage] = useState(1);
  const [typeFilter, setTypeFilter] = useState<string | undefined>();
  const [ackFilter, setAckFilter] = useState<boolean | undefined>(false);
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['events', page, typeFilter, ackFilter],
    queryFn: () => fetchEvents({
      page,
      page_size: 20,
      event_type: typeFilter,
      acknowledged: ackFilter,
    }),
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
      title: '时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 160,
      render: (v: string) => (
        <span style={{ fontSize: 13, color: '#555' }}>
          {dayjs(v).format('YYYY-MM-DD HH:mm:ss')}
        </span>
      ),
    },
    {
      title: '类型',
      dataIndex: 'event_type',
      key: 'event_type',
      width: 130,
      render: (v: string) => {
        const m = eventMeta[v] || { color: '#999', label: v, icon: null };
        return (
          <Tag color={m.color} icon={m.icon} style={{ borderRadius: 4, padding: '2px 8px' }}>
            {m.label}
          </Tag>
        );
      },
    },
    {
      title: '摄像头',
      dataIndex: 'camera_id',
      key: 'camera_id',
      width: 110,
      render: (v: string) => (
        <Tag style={{ borderRadius: 4 }}>{v}</Tag>
      ),
    },
    {
      title: '人员',
      dataIndex: 'identity_name',
      key: 'identity_name',
      width: 100,
      render: (v: string | null) =>
        v ? <strong>{v}</strong> : <span style={{ color: '#bbb' }}>-</span>,
    },
    {
      title: '置信度',
      dataIndex: 'confidence',
      key: 'confidence',
      width: 100,
      render: (v: number) => {
        if (!v || v <= 0) return <span style={{ color: '#bbb' }}>-</span>;
        const pct = (v * 100).toFixed(0);
        const color = Number(pct) >= 80 ? '#52c41a' : Number(pct) >= 60 ? '#fa8c16' : '#ff4d4f';
        return (
          <span style={{ color, fontWeight: 600, fontSize: 14 }}>
            {pct}%
          </span>
        );
      },
    },
    {
      title: '状态',
      dataIndex: 'acknowledged',
      key: 'acknowledged',
      width: 110,
      render: (v: boolean) =>
        v ? (
          <Badge status="success" text="已确认" />
        ) : (
          <Badge status="processing" text="未处理" />
        ),
    },
    {
      title: '操作',
      key: 'actions',
      width: 100,
      render: (_: unknown, record: EventItem) =>
        !record.acknowledged && (
          <Button
            type="link"
            size="small"
            icon={<CheckCircleOutlined />}
            onClick={() => ackMutation.mutate(record.id)}
            loading={ackMutation.isPending}
          >
            确认
          </Button>
        ),
    },
  ];

  const items = data?.data.items || [];
  const total = data?.data.total || 0;

  return (
    <Card bordered={false} style={{ borderRadius: 8 }}>
      <Space style={{ marginBottom: 16 }} size="middle">
        <Select
          placeholder="全部类型"
          allowClear
          style={{ width: 150 }}
          value={typeFilter}
          onChange={setTypeFilter}
          options={Object.entries(eventLabels).map(([k, v]) => ({ value: k, label: v }))}
        />
        <Select
          placeholder="确认状态"
          style={{ width: 120 }}
          value={ackFilter}
          onChange={setAckFilter}
          options={[
            { value: undefined, label: '全部' },
            { value: false, label: '未处理' },
            { value: true, label: '已确认' },
          ]}
        />
        <Tag color="blue">{total} 条记录</Tag>
      </Space>
      <Table
        rowKey="id"
        columns={columns}
        dataSource={items}
        loading={isLoading}
        size="middle"
        pagination={{
          current: page,
          pageSize: 20,
          total,
          onChange: setPage,
          showSizeChanger: false,
          showTotal: (t) => `共 ${t} 条`,
        }}
        style={{ borderRadius: 8, overflow: 'hidden' }}
      />
    </Card>
  );
}
