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
      const res: any = await adminService.getAuditLogs({
        action: actionFilter || undefined,
        target_type: targetTypeFilter || undefined,
        actor_id: actorIdFilter || undefined,
      });

      // Trích mảng an toàn
      const list = Array.isArray(res)
        ? res
        : Array.isArray(res?.logs)
        ? res.logs
        : Array.isArray(res?.audit_logs)
        ? res.audit_logs
        : Array.isArray(res?.items)
        ? res.items
        : Array.isArray(res?.data)
        ? res.data
        : [];

      setLogs(list);
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi tải nhật ký kiểm toán');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, [actionFilter, targetTypeFilter, actorIdFilter]);

  return (
    <div style={{ background: '#fff', borderRadius: 8, padding: 20, border: '1px solid #e2e8f0' }}>
      <h3 style={{ marginTop: 0, marginBottom: 16 }}>Nhật ký kiểm toán (#62)</h3>

      {errorMessage && (
        <div style={{ background: '#fee2e2', border: '1px solid #ef4444', color: '#b91c1c', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}>
          ⚠️ {errorMessage}
        </div>
      )}

      {/* Bộ lọc kiểm toán */}
      <div style={{ display: 'flex', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
        <input
          type="text"
          placeholder="Lọc theo hành động (VD: report.resolve)..."
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, width: 260 }}
        />
        <input
          type="text"
          placeholder="Loại đối tượng (VD: course, post)..."
          value={targetTypeFilter}
          onChange={(e) => setTargetTypeFilter(e.target.value)}
          style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, width: 220 }}
        />
        <input
          type="number"
          placeholder="ID người thao tác..."
          value={actorIdFilter}
          onChange={(e) => setActorIdFilter(e.target.value)}
          style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, width: 160 }}
        />
      </div>

      {loading ? (
        <p style={{ color: '#64748b' }}>Đang tải nhật ký...</p>
      ) : !logs || logs.length === 0 ? (
        <p style={{ color: '#64748b', fontStyle: 'italic' }}>Không có lịch sử thao tác nào.</p>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
          <thead>
            <tr style={{ background: '#f8fafc', borderBottom: '2px solid #e2e8f0', color: '#475569', fontSize: '0.9rem' }}>
              <th style={{ padding: '10px 12px' }}>Thời gian</th>
              <th style={{ padding: '10px 12px' }}>Người thực hiện</th>
              <th style={{ padding: '10px 12px' }}>Hành động (Action)</th>
              <th style={{ padding: '10px 12px' }}>Đối tượng tác động</th>
            </tr>
          </thead>
          <tbody>
            {Array.isArray(logs) && logs.map((log) => (
              <tr key={log.id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                <td style={{ padding: '12px', fontSize: '0.85rem', color: '#64748b' }}>
                  {new Date(log.created_at).toLocaleString('vi-VN')}
                </td>
                <td style={{ padding: '12px', fontWeight: 500 }}>
                  {log.actor_name ? `${log.actor_name} (#${log.actor_id})` : `Tài khoản #${log.actor_id}`}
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