import { useState, useEffect } from 'react';
import { adminService, type ContentReport } from '../../services/adminService';
import { Icon } from '../../components/Icon'

export function ContentReports() {
  const [reports, setReports] = useState<ContentReport[]>([]);
  // Mặc định là 'open' theo chuẩn backend
  const [statusFilter, setStatusFilter] = useState<'open' | 'actioned' | 'dismissed' | ''>('open');
  const [targetTypeFilter, setTargetTypeFilter] = useState<'thread' | 'post' | 'course' | 'lesson' | ''>('');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const fetchReports = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const items = await adminService.getContentReports({
        status: statusFilter,
        target_type: targetTypeFilter,
      });
      setReports(items);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to load content reports.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports();
  }, [statusFilter, targetTypeFilter]);

  // Xử lý Actioned / Dismissed trực tiếp không dùng confirm/alert
  const handleResolve = async (id: number, status: 'actioned' | 'dismissed') => {
    try {
      setErrorMessage(null);
      setSuccessMessage(null);
      await adminService.resolveContentReport(id, status);
      
      const actionLabel = status === 'actioned' ? 'actioned and hidden' : 'dismissed';
      setSuccessMessage(`Report #${id} has been successfully ${actionLabel}.`);
      fetchReports();
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to update report.');
    }
  };

  return (
    <div style={{ background: 'var(--sheet)', borderRadius: 8, padding: 24, border: '1px solid var(--rule)' }}>
      <h3 style={{ marginTop: 0, marginBottom: 16 }}>Content Reports</h3>

      {/* Thông báo lỗi inline */}
      {errorMessage && (
        <div 
          role="alert"
          style={{ background: 'var(--danger-wash)', border: '1px solid var(--danger)', color: 'var(--danger-deep)', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}
        >
          <Icon name="alert" /> {errorMessage}
        </div>
      )}

      {/* Thông báo thành công inline */}
      {successMessage && (
        <div 
          role="status"
          style={{ background: 'var(--ok-wash)', border: '1px solid var(--ok)', color: 'var(--ok-deep)', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}
        >
          <Icon name="check" /> {successMessage}
        </div>
      )}

      {/* Thanh bộ lọc chuẩn schema */}
      <div style={{ display: 'flex', gap: 16, marginBottom: 20, flexWrap: 'wrap' }}>
        <div>
          <label style={{ marginRight: 8, fontSize: '0.875rem', color: 'var(--ink-soft)', fontWeight: 500 }}>Status:</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as any)}
            aria-label="Filter reports by status"
            style={{ padding: '8px 12px', borderRadius: 6, border: '1px solid var(--rule-strong)', background: 'var(--sheet)' }}
          >
            <option value="open">Open (Pending review)</option>
            <option value="actioned">Actioned (Resolved / Hidden)</option>
            <option value="dismissed">Dismissed</option>
            <option value="">All Statuses</option>
          </select>
        </div>

        <div>
          <label style={{ marginRight: 8, fontSize: '0.875rem', color: 'var(--ink-soft)', fontWeight: 500 }}>Target Type:</label>
          <select
            value={targetTypeFilter}
            onChange={(e) => setTargetTypeFilter(e.target.value as any)}
            aria-label="Filter reports by target type"
            style={{ padding: '8px 12px', borderRadius: 6, border: '1px solid var(--rule-strong)', background: 'var(--sheet)' }}
          >
            <option value="">All Types</option>
            <option value="course">Course</option>
            <option value="lesson">Lesson</option>
            <option value="thread">Forum Thread</option>
            <option value="post">Post / Comment</option>
          </select>
        </div>
      </div>

      {/* Bảng danh sách báo cáo */}
      {loading ? (
        <p style={{ color: 'var(--ink-faint)' }}>Loading content reports...</p>
      ) : reports.length === 0 ? (
        <p style={{ color: 'var(--ink-faint)', fontStyle: 'italic' }}>No content reports matching the selected filters.</p>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
          <thead>
            <tr style={{ background: 'var(--sheet-tint)', borderBottom: '2px solid var(--rule)', color: 'var(--ink-soft)', fontSize: '0.875rem' }}>
              <th style={{ padding: '12px' }}>Reporter</th>
              <th style={{ padding: '12px' }}>Target</th>
              <th style={{ padding: '12px' }}>Reason</th>
              <th style={{ padding: '12px' }}>Content Excerpt</th>
              <th style={{ padding: '12px' }}>Status</th>
              <th style={{ padding: '12px', textAlign: 'center' }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {reports.map((r) => {
              const isOpen = r.status === 'open';
              return (
                <tr key={r.id} style={{ borderBottom: '1px solid var(--sheet-sunk)' }}>
                  <td style={{ padding: '12px', fontWeight: 500 }}>
                    {r.reporter_name || `User #${r.reporter_id}`}
                  </td>
                  <td style={{ padding: '12px' }}>
                    <span style={{ background: 'var(--accent-wash)', color: 'var(--accent-deep)', padding: '3px 8px', borderRadius: 4, fontSize: '0.85rem' }}>
                      {r.target_type} #{r.target_id}
                    </span>
                    {r.target_hidden && (
                      <span style={{ marginLeft: 6, background: 'var(--danger-wash)', color: 'var(--danger-deep)', padding: '2px 6px', borderRadius: 4, fontSize: '0.75rem', fontWeight: 600 }}>
                        HIDDEN
                      </span>
                    )}
                  </td>
                  <td style={{ padding: '12px', color: 'var(--ink)' }}>{r.reason}</td>
                  <td style={{ padding: '12px', maxWidth: 280, color: 'var(--ink-faint)', fontSize: '0.85rem', fontStyle: 'italic' }}>
                    {r.target_excerpt || '(No excerpt provided)'}
                  </td>
                  <td style={{ padding: '12px' }}>
                    <span style={{
                      padding: '4px 8px',
                      borderRadius: 4,
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      background: isOpen ? 'var(--warn-wash)' : r.status === 'actioned' ? 'var(--danger-wash)' : 'var(--sheet-sunk)',
                      color: isOpen ? 'var(--warn-deep)' : r.status === 'actioned' ? 'var(--danger-deep)' : 'var(--ink-soft)',
                      textTransform: 'uppercase',
                    }}>
                      {r.status}
                    </span>
                  </td>
                  <td style={{ padding: '12px', textAlign: 'center' }}>
                    {isOpen ? (
                      <div style={{ display: 'flex', gap: 6, justifyContent: 'center' }}>
                        <button
                          type="button"
                          onClick={() => handleResolve(r.id, 'actioned')}
                          aria-label={`Action report ${r.id}`}
                          style={{
                            background: 'var(--danger)',
                            color: 'var(--sheet)',
                            border: 'none',
                            padding: '6px 12px',
                            borderRadius: 4,
                            cursor: 'pointer',
                            fontSize: '0.85rem',
                            fontWeight: 500,
                          }}
                        >
                          Action
                        </button>
                        <button
                          type="button"
                          onClick={() => handleResolve(r.id, 'dismissed')}
                          aria-label={`Dismiss report ${r.id}`}
                          style={{
                            background: 'var(--sheet-sunk)',
                            color: 'var(--ink)',
                            border: '1px solid var(--rule-strong)',
                            padding: '6px 12px',
                            borderRadius: 4,
                            cursor: 'pointer',
                            fontSize: '0.85rem',
                            fontWeight: 500,
                          }}
                        >
                          Dismiss
                        </button>
                      </div>
                    ) : (
                      <span style={{ color: 'var(--ink-ghost)', fontSize: '0.85rem', fontStyle: 'italic' }}>Resolved</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}