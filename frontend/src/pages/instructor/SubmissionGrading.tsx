import { useState, useEffect } from 'react';
import { courseService, type SubmissionItem } from '../../services/courseService';

export function SubmissionGrading({ assessmentId }: { assessmentId: number | string }) {
  const [submissions, setSubmissions] = useState<SubmissionItem[]>([]);
  const [grades, setGrades] = useState<{ [id: number]: { grade: string; feedback: string } }>({});
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchSubmissions = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const data = await courseService.getSubmissions(assessmentId);
      setSubmissions(data || []);
      // Khởi tạo state điểm và nhận xét ban đầu
      const initialGrades: { [id: number]: { grade: string; feedback: string } } = {};
      data?.forEach((sub) => {
        initialGrades[sub.id] = {
          grade: sub.grade !== null ? String(sub.grade) : '',
          feedback: sub.feedback || '',
        };
      });
      setGrades(initialGrades);
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi tải danh sách bài nộp');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (assessmentId) fetchSubmissions();
  }, [assessmentId]);

  const handleSaveGrade = async (subId: number) => {
    const input = grades[subId];
    if (!input || input.grade === '') {
      setErrorMessage('Vui lòng nhập điểm số trước khi lưu.');
      return;
    }

    const numGrade = parseFloat(input.grade);
    if (isNaN(numGrade) || numGrade < 0 || numGrade > 10) {
      setErrorMessage('Điểm số phải là số hợp lệ từ 0 đến 10.');
      return;
    }

    setErrorMessage(null);
    try {
      await courseService.gradeSubmission(subId, {
        grade: numGrade,
        feedback: input.feedback || '',
      });
      alert('Đã lưu điểm và gửi phản hồi thành công!');
      fetchSubmissions();
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi lưu điểm bài tập');
    }
  };

  return (
    <div style={{ background: '#fff', padding: 20, borderRadius: 8, border: '1px solid #e2e8f0' }}>
      <h3 style={{ marginTop: 0, marginBottom: 16 }}>Chấm bài nộp dạng file (#55)</h3>

      {errorMessage && (
        <div style={{ background: '#fee2e2', border: '1px solid #ef4444', color: '#b91c1c', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}>
          ⚠️ {errorMessage}
        </div>
      )}

      {loading ? (
        <p style={{ color: '#64748b' }}>Đang tải danh sách bài làm...</p>
      ) : submissions.length === 0 ? (
        <p style={{ color: '#64748b', fontStyle: 'italic' }}>Chưa có học viên nào nộp bài tập này.</p>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
          <thead>
            <tr style={{ background: '#f8fafc', borderBottom: '2px solid #e2e8f0', color: '#475569', fontSize: '0.9rem' }}>
              <th style={{ padding: '10px 12px' }}>Học viên</th>
              <th style={{ padding: '10px 12px' }}>Thời gian nộp</th>
              <th style={{ padding: '10px 12px' }}>File bài làm</th>
              <th style={{ padding: '10px 12px', width: 90 }}>Điểm (0-10)</th>
              <th style={{ padding: '10px 12px' }}>Nhận xét / Phản hồi</th>
              <th style={{ padding: '10px 12px', textAlign: 'center' }}>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {submissions.map((sub) => (
              <tr key={sub.id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                <td style={{ padding: '12px' }}>
                  <div style={{ fontWeight: 500 }}>{sub.student_name}</div>
                  <small style={{ color: '#64748b' }}>{sub.student_email}</small>
                </td>
                <td style={{ padding: '12px', fontSize: '0.85rem', color: '#64748b' }}>
                  {new Date(sub.submitted_at).toLocaleString('vi-VN')}
                </td>
                <td style={{ padding: '12px' }}>
                  <a
                    href={sub.file_url}
                    target="_blank"
                    rel="noreferrer"
                    style={{ color: '#2563eb', textDecoration: 'underline', fontSize: '0.9rem' }}
                  >
                    📥 {sub.file_name || 'Tải file bài nộp'}
                  </a>
                </td>
                <td style={{ padding: '12px' }}>
                  <input
                    type="number"
                    step="0.25"
                    min="0"
                    max="10"
                    value={grades[sub.id]?.grade ?? ''}
                    onChange={(e) => setGrades({
                      ...grades,
                      [sub.id]: { ...grades[sub.id], grade: e.target.value }
                    })}
                    style={{ width: '70px', padding: '6px', border: '1px solid #cbd5e1', borderRadius: 4 }}
                  />
                </td>
                <td style={{ padding: '12px' }}>
                  <input
                    type="text"
                    placeholder="Ghi nhận xét cho học viên..."
                    value={grades[sub.id]?.feedback ?? ''}
                    onChange={(e) => setGrades({
                      ...grades,
                      [sub.id]: { ...grades[sub.id], feedback: e.target.value }
                    })}
                    style={{ width: '100%', padding: '6px 10px', border: '1px solid #cbd5e1', borderRadius: 4 }}
                  />
                </td>
                <td style={{ padding: '12px', textAlign: 'center' }}>
                  <button
                    type="button"
                    onClick={() => handleSaveGrade(sub.id)}
                    style={{
                      background: '#16a34a',
                      color: '#fff',
                      border: 'none',
                      padding: '6px 12px',
                      borderRadius: 4,
                      cursor: 'pointer',
                      fontSize: '0.85rem',
                    }}
                  >
                    Lưu điểm
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}