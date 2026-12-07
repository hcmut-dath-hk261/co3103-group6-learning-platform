import { useState, useEffect, type FormEvent } from 'react';
import { adminService, type AuditLog } from '../../services/adminService';

const PAGE_SIZE = 20;

export function AuditLogs() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [actionFilter, setActionFilter] = useState('');
  const [targetTypeFilter, setTargetTypeFilter] = useState('');
  const [actorIdFilter, setActorIdFilter] = useState('');
  const [appliedFilters, setAppliedFilters] = useState({
    action: '',
    targetType: '',
    actorId: '',
  });
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const fetchLogs = async () => {
      setLoading(true);
      setErrorMessage(null);
      try {
        const res = await adminService.getAuditLogs({
          action: appliedFilters.action || undefined,
          target_type: appliedFilters.targetType || undefined,
          actor_id: appliedFilters.actorId ? Number(appliedFilters.actorId) : undefined,
          page,
          page_size: PAGE_SIZE,
        });
        if (cancelled) return;
        setLogs(res.items);
        setTotal(res.total);
      } catch (err: any) {
        if (!cancelled) {
          setErrorMessage(err.message || 'Failed to load audit logs.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void fetchLogs();
    return () => {
      cancelled = true;
    };
  }, [appliedFilters, page]);

  const handleApplyFilters = (e: FormEvent) => {
    e.preventDefault();
    setPage(1);
    setAppliedFilters({
      action: actionFilter.trim(),
      targetType: targetTypeFilter.trim(),
      actorId: actorIdFilter.trim(),
    });
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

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

      <form onSubmit={handleApplyFilters} style={{ display: 'flex', gap: 12, marginBottom: 16, flexWrap: 'wrap', alignItems: 'center' }}>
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
          type="text"
          inputMode="numeric"
          aria-label="Filter by actor ID"
          placeholder="Actor ID (numbers only)..."
          value={actorIdFilter}
          onChange={(e) => setActorIdFilter(e.target.value.replace(/\D/g, ''))}
          style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, width: 180 }}
        />
        <button
          type="submit"
          style={{ padding: '6px 16px', background: '#2563eb', color: '#fff', border: 'none', borderRadius: 4, cursor: 'pointer', fontWeight: 500 }}
        >
          Apply Filters
        </button>
      </form>

      {loading ? (
        <p style={{ color: '#64748b' }}>Loading audit logs...</p>
      ) : logs.length === 0 ? (
        <p style={{ color: '#64748b', fontStyle: 'italic' }}>No audit log entries found.</p>
      ) : (
        <>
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

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 16, fontSize: '0.875rem', color: '#475569' }}>
            <span>
              Page {page} of {totalPages} ({total} entries)
            </span>
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, background: '#fff', cursor: page <= 1 ? 'not-allowed' : 'pointer' }}
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages || loading}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, background: '#fff', cursor: page >= totalPages ? 'not-allowed' : 'pointer' }}
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}