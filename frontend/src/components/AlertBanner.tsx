import { useState, useEffect } from 'react';
import { Alert } from 'antd';

interface AlertItem {
  id: number;
  event_type: string;
  camera_id: string;
  identity_name: string | null;
  created_at: string;
}

// 全局事件总线 — 后续 WebSocket 事件流接入点
const alertBus = {
  _listeners: new Set<(a: AlertItem) => void>(),
  push(alert: AlertItem) {
    this._listeners.forEach(fn => fn(alert));
  },
  subscribe(fn: (a: AlertItem) => void) {
    this._listeners.add(fn);
    return () => { this._listeners.delete(fn); };
  },
};

export { alertBus };

export default function AlertBanner() {
  const [alerts, setAlerts] = useState<AlertItem[]>([]);

  useEffect(() => {
    return alertBus.subscribe((alert) => {
      setAlerts(prev => [alert, ...prev].slice(0, 5));
    });
  }, []);

  if (alerts.length === 0) return null;

  return (
    <div style={{ position: 'fixed', top: 48, left: 220, right: 0, zIndex: 1000 }}>
      {alerts.map(a => (
        <Alert
          key={a.id}
          message={`${a.event_type} — ${a.camera_id}`}
          description={a.identity_name || 'Unknown person'}
          type="error"
          banner
          closable
          onClose={() => setAlerts(prev => prev.filter(x => x.id !== a.id))}
        />
      ))}
    </div>
  );
}
