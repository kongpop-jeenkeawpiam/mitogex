import React from 'react';
import { Info } from 'lucide-react';

interface EmptyStateProps {
  title: string;
  description: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({ title, description, action }) => (
  <div className="panel" style={{ padding: '28px 24px', background: 'var(--surface-muted)' }}>
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
      <Info size={20} color="var(--brand-blue)" aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }} />
      <div>
        <h3 style={{ margin: '0 0 6px', fontSize: 17, fontWeight: 700, color: 'var(--ink-primary)' }}>
          {title}
        </h3>
        <p style={{ margin: 0, color: 'var(--ink-muted)', maxWidth: 640 }}>{description}</p>
        {action && <div style={{ marginTop: 14 }}>{action}</div>}
      </div>
    </div>
  </div>
);
