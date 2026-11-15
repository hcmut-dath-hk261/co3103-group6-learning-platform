import { useState, useEffect } from 'react';
import { adminService, type ContentReport } from '../../services/adminService';

export function ContentReports() {
  const [reports, setReports] = useState<ContentReport[]>([]);
  const [statusFilter, setStatusFilter] = useState<'pending' | 'actioned' | 'dismissed' | ''>('pending');
  const [targetTypeFilter, setTargetTypeFilter] = useState<'thread' | 'post' | 'course' | 'lesson' | ''>('');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchReports = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const data = await adminService.getContentReports({
        status: statusFilter,
        target_type: targetTypeFilter,
      });
      setReports(data || []);
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi tải danh sách báo cáo vi phạm');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports();
  }, [statusFilter, targetTypeFilter]);

  const handleResolve = async (id: number, action: 'actioned' | 'dismissed') => {
    const isActioned = action === 'actioned';
    const confirmPrompt = isActioned
      ? 'Hệ thống sẽ ẨN thread/post hoặc GỠ XUẤT BẢN khoá học này. Bạn chắc chắn chứ?'
      : 'Bác bỏ báo cáo và giữ nguyên nội dung?';

    if (!confirm(confirmPrompt)) return;

    try {
      setErrorMessage(null);
      await adminService.resolveContentReport(id, action);
      alert(`Đã ${isActioned ? 'xử lý và ẩn vi phạm' : 'bác bỏ báo cáo'} thành công!`);
      fetchReports();
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi xử lý báo cáo');
    }
  };

  return (
    <div style={{ background: '#fff', borderRadius: 8, padding: 20, border: '1px solid #e2e8f0' }}>
      <h3 style={{ marginTop: 0, marginBottom: 16 }}>Xử lý báo cáo vi phạm (#62)</h3>

      {/* Banner lỗi server theo chuẩn #60 */}
      {errorMessage && (
        <div style={{ background: '#fee2e2', border: '1px solid #ef4444', color: '#b91c1c', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}>
          ⚠️ {errorMessage}
        </div>
      )}

      {/* Thanh bộ lọc */}
      <div style={{ display: 'flex', gap: 16, marginBottom: 16, flexWrap: 'wrap' }}>
        <div>
          <label style={{ marginRight: 6, fontSize: '0.9rem', color: '#475569' }}>Trạng thái:</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as any)}
            style={{ padding: '6px 10px', borderRadius: 4, border: '1px solid #cbd5e1' }}
          >
            <option value="pending">Chờ xử lý (Pending)</option>
            <option value="actioned">Đã xử lý / Ẩn (Actioned)</option>
            <option value="dismissed">Đã bác bỏ (Dismissed)</option>
            <option value="">Tất cả</option>
          </select>
        </div>

        <div>
          <label style={{ marginRight: 6, fontSize: '0.9rem', color: '#475569' }}>Loại đối tượng:</label>
          <select
            value={targetTypeFilter}
            onChange={(e) => setTargetTypeFilter(e.target.value as any)}
            style={{ padding: '6px 10px', borderRadius: 4, border: '1px solid #cbd5e1' }}
          >
            <option value="">Tất cả đối tượng</option>
            <option value="course">Khoá học (Course)</option>
            <option value="lesson">Bài học (Lesson)</option>
            <option value="thread">Chủ đề diễn đàn (Thread)</option>
            <option value="post">Bài viết/Bình luận (Post)</option>
          </select>
        </div>
      </div>

      {/* Bảng báo cáo */}
      {loading ? (
        <p style={{ color: '#64748b' }}>Đang tải báo cáo...</p>
      ) : reports.length === 0 ? (
        <p style={{ color: '#64748b', fontStyle: 'italic' }}>Không có báo cáo vi phạm nào phù hợp bộ lọc.</p>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
          <thead>
            <tr style={{ background: '#f8fafc', borderBottom: '2px solid #e2e8f0', color: '#475569', fontSize: '0.9rem' }}>
              <th style={{ padding: '10px 12px' }}>Người báo cáo</th>
              <th style={{ padding: '10px 12px' }}>Đối tượng</th>
              <th style={{ padding: '10px 12px' }}>Lý do</th>
              <th style={{ padding: '10px 12px' }}>Trích đoạn nội dung</th>
              <th style={{ padding: '10px 12px' }}>Trạng thái</th>
              <th style={{ padding: '10px 12px', textAlign: 'center' }}>Hành động</th>
            </tr>
          </thead>
          <tbody>
            {reports.map((r) => (
              <tr key={r.id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                <td style={{ padding: '12px', fontWeight: 500 }}>
                  {r.reporter_name || `Người dùng #${r.reporter_id}`}
                </td>
                <td style={{ padding: '12px' }}>
                  <span style={{ background: '#e0f2fe', color: '#0369a1', padding: '3px 8px', borderRadius: 4, fontSize: '0.85rem' }}>
                    {r.target_type} #{r.target_id}
                  </span>
                  {r.target_hidden && (
                    <span style={{ marginLeft: 6, background: '#fee2e2', color: '#b91c1c', padding: '2px 6px', borderRadius: 4, fontSize: '0.75rem' }}>
                      Đã ẩn
                    </span>
                  )}
                </td>
                <td style={{ padding: '12px', color: '#334155' }}>{r.reason}</td>
                <td style={{ padding: '12px', maxWidth: 280, color: '#64748b', fontSize: '0.85rem', fontStyle: 'italic' }}>
                  {r.target_excerpt || '(Không có trích đoạn)'}
                </td>
                <td style={{ padding: '12px' }}>
                  <span style={{
                    padding: '3px 8px',
                    borderRadius: 4,
                    fontSize: '0.8rem',
                    fontWeight: 'bold',
                    background: r.status === 'pending' ? '#fef3c7' : r.status === 'actioned' ? '#fee2e2' : '#f1f5f9',
                    color: r.status === 'pending' ? '#b45309' : r.status === 'actioned' ? '#b91c1c' : '#475569',
                  }}>
                    {r.status.toUpperCase()}
                  </span>
                </td>
                <td style={{ padding: '12px', textAlign: 'center' }}>
                  {r.status === 'pending' ? (
                    <div style={{ display: 'flex', gap: 6, justifyContent: 'center' }}>
                      <button
                        type="button"
                        onClick={() => handleResolve(r.id, 'actioned')}
                        style={{ background: '#dc2626', color: '#fff', border: 'none', padding: '5px 10px', borderRadius: 4, cursor: 'pointer', fontSize: '0.85rem' }}
                      >
                        Ẩn vi phạm
                      </button>
                      <button
                        type="button"
                        onClick={() => handleResolve(r.id, 'dismissed')}
                        style={{ background: '#e2e8f0', color: '#1e293b', border: 'none', padding: '5px 10px', borderRadius: 4, cursor: 'pointer', fontSize: '0.85rem' }}
                      >
                        Bác bỏ
                      </button>
                    </div>
                  ) : (
                    <span style={{ color: '#94a3b8', fontSize: '0.85rem' }}>Đã giải quyết</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}