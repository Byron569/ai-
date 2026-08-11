import { useState, useEffect } from 'react';
import { Alert } from 'antd';

interface AlertItem {
  id: number;
  event_type: string;
  camera_id: string;
  identity_name: string | null;
  created_at: string;
}

export default function AlertBanner() {
  const [alerts, setAlerts] = useState<AlertItem[]>([]);

  // In a real implementation, this would subscribe to WS events.
  // For now, show a placeholder.
  if (alerts.length === 0) return null;

  return (
    <div style={{ position: 'fixed', top: 0, left: 200, right: 0, zIndex: 1000 }}>
      {alerts.map(a => (
        <Alert
          key={a.id}
          message={`${a.event_type} — ${a.camera_id}`}
          description={a.identity_name || 'Unknown person'}
          type="error"
          banner
          closable
        />
      ))}
    </div>
  );
}
