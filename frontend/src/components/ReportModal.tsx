import { useState } from 'react';
import { notificationService } from '../services/notificationService';

interface ReportModalProps {
  targetType: 'thread' | 'post' | 'course' | 'lesson';
  targetId: number;
  isOpen: boolean;
  onClose: () => void;
}

export function ReportModal({ targetType, targetId, isOpen, onClose }: ReportModalProps) {
  const [reason, setReason] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reason.trim()) {
      setErrorMessage('Vui lòng nhập lý do báo cáo vi phạm.');
      return;
    }

    setLoading(true);
    setErrorMessage(null);

    try {
      await notificationService.reportContent({
        target_type: targetType,
        target_id: targetId,
        reason: reason.trim(),
      });
      alert('Đã gửi báo cáo vi phạm tới Ban quản trị. Cảm ơn bạn!');
      setReason('');
      onClose();
    } catch (err: any) {
      // Quy chuẩn #68: Trùng báo cáo còn mở trả 409 already_reported
      if (err.status === 409 || err.message?.includes('already_reported')) {
        setErrorMessage('Nội dung này đã được báo cáo và đang chờ Ban quản trị duyệt.');
      } else {
        setErrorMessage(err.message || 'Lỗi khi gửi báo cáo');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{
      position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
      background: 'rgba(0,0,0,0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 9999
    }}>
      <div style={{ background: '#fff', padding: 24, borderRadius: 8, width: 420, maxWidth: '90%' }}>
        <h3 style={{ marginTop: 0, marginBottom: 12 }}>🚩 Báo cáo nội dung vi phạm</h3>
        <p style={{ fontSize: '0.85rem', color: '#64748b', margin: '0 0 12px' }}>
          Đối tượng: <strong>{targetType} #{targetId}</strong>
        </p>

        {errorMessage && (
          <div style={{ background: '#fee2e2', border: '1px solid #ef4444', color: '#b91c1c', padding: 8, borderRadius: 4, marginBottom: 12, fontSize: '0.85rem' }}>
            ⚠️ {errorMessage}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <textarea
            rows={4}
            placeholder="Nêu rõ nội dung vi phạm (Spam, nội dung phản cảm, bản quyền...)..."
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            style={{ width: '100%', padding: '8px 10px', borderRadius: 4, border: '1px solid #cbd5e1', resize: 'vertical' }}
          />

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 16 }}>
            <button
              type="button"
              onClick={onClose}
              style={{ background: '#e2e8f0', color: '#334155', border: 'none', padding: '6px 14px', borderRadius: 4, cursor: 'pointer' }}
            >
              Huỷ bỏ
            </button>
            <button
              type="submit"
              disabled={loading}
              style={{ background: '#dc2626', color: '#fff', border: 'none', padding: '6px 14px', borderRadius: 4, cursor: 'pointer' }}
            >
              {loading ? 'Đang gửi...' : 'Gửi báo cáo'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}