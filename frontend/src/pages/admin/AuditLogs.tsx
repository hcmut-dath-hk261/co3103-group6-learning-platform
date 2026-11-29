import { useState, useEffect } from 'react';
import { adminService, type AuditLog } from '../../services/adminService';

export function AuditLogs() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [actionFilter, setActionFilter] = useState('');
  const [targetTypeFilter, setTargetTypeFilter] = useState('');
  const [actorIdFilter, setActorIdFilter] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchLogs = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const items = await adminService.getAuditLogs({
        action: actionFilter.trim() || undefined,
        target_type: targetTypeFilter.trim() || undefined,
        actor_id: actorIdFilter.trim() || undefined,
      });
      setLogs(items);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to load audit logs.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, [actionFilter, targetTypeFilter, actorIdFilter]);

  return (
    <div style={{ background: '#fff', borderRadius: 8, padding: 20, border: '1px solid #e2e8f0' }}>
      <h3 style={{ marginTop: 0, marginBottom: 16 }}>Audit Log</h3>

      {errorMessage && (
        <div
          role="alert"
          style={{ background: '#fee2e2', border: '1px solid #ef4444', color: '#b91c1c', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}
        >
          ⚠️ {errorMessage}
        </div>
      )}

      {/* Auto-filtering inputs */}
      <div style={{ display: 'flex', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
        <input
          type="text"
          aria-label="Filter by action"
          placeholder="Filter by action (e.g. report.resolve)..."
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, width: 260 }}
        />
        <input
          type="text"
          aria-label="Filter by target type"
          placeholder="Target type (e.g. course, post)..."
          value={targetTypeFilter}
          onChange={(e) => setTargetTypeFilter(e.target.value)}
          style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, width: 220 }}
        />
        <input
          type="number"
          aria-label="Filter by actor ID"
          placeholder="Actor ID..."
          value={actorIdFilter}
          onChange={(e) => setActorIdFilter(e.target.value)}
          style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, width: 160 }}
        />
      </div>

      {loading ? (
        <p style={{ color: '#64748b' }}>Loading audit logs...</p>
      ) : logs.length === 0 ? (
        <p style={{ color: '#64748b', fontStyle: 'italic' }}>No audit log entries found.</p>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
          <thead>
            <tr style={{ background: '#f8fafc', borderBottom: '2px solid #e2e8f0', color: '#475569', fontSize: '0.875rem' }}>
              <th style={{ padding: '10px 12px' }}>Timestamp</th>
              <th style={{ padding: '10px 12px' }}>Actor</th>
              <th style={{ padding: '10px 12px' }}>Action</th>
              <th style={{ padding: '10px 12px' }}>Target</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((log) => (
              <tr key={log.id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                <td style={{ padding: '12px', fontSize: '0.85rem', color: '#64748b' }}>
                  {new Date(log.created_at).toLocaleString('en-US')}
                </td>
                <td style={{ padding: '12px', fontWeight: 500 }}>
                  {log.actor_name ? `${log.actor_name} (#${log.actor_id})` : `User #${log.actor_id}`}
                </td>
                <td style={{ padding: '12px' }}>
                  <span style={{ background: '#eff6ff', color: '#1d4ed8', padding: '3px 8px', borderRadius: 4, fontFamily: 'monospace', fontSize: '0.85rem' }}>
                    {log.action}
                  </span>
                </td>
                <td style={{ padding: '12px' }}>
                  <span style={{ background: '#f1f5f9', color: '#334155', padding: '3px 8px', borderRadius: 4, fontSize: '0.85rem' }}>
                    {log.target_type} #{log.target_id}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}