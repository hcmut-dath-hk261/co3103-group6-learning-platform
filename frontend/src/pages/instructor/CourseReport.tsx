import { useState, useEffect } from 'react';
import { courseService, type CourseReportData } from '../../services/courseService';

export function CourseReport({ courseId }: { courseId: number | string }) {
  const [report, setReport] = useState<CourseReportData | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const fetchReport = async () => {
      setLoading(true);
      setErrorMessage(null);
      try {
        const data = await courseService.getCourseReport(courseId);
        setReport(data);
      } catch (err: any) {
        setErrorMessage(err.message || 'Lỗi khi tải báo cáo khoá học');
      } finally {
        setLoading(false);
      }
    };

    if (courseId) fetchReport();
  }, [courseId]);

  return (
    <div style={{ background: '#fff', padding: 20, borderRadius: 8, border: '1px solid #e2e8f0' }}>
      <h3 style={{ marginTop: 0, marginBottom: 16 }}>Báo cáo số liệu khoá học (#64)</h3>

      {errorMessage && (
        <div style={{ background: '#fee2e2', border: '1px solid #ef4444', color: '#b91c1c', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}>
          ⚠️ {errorMessage}
        </div>
      )}

      {loading ? (
        <p style={{ color: '#64748b' }}>Đang tổng hợp dữ liệu báo cáo...</p>
      ) : report ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 16 }}>
          {/* Card 1: Số ghi danh */}
          <div style={{ padding: 18, background: '#f8fafc', borderRadius: 8, border: '1px solid #e2e8f0' }}>
            <span style={{ fontSize: '0.85rem', color: '#64748b' }}>Tổng số ghi danh</span>
            <h2 style={{ margin: '8px 0 0', color: '#2563eb', fontSize: '28px' }}>{report.total_enrollments}</h2>
            <small style={{ color: '#94a3b8' }}>học viên tham gia</small>
          </div>

          {/* Card 2: Tỉ lệ hoàn thành */}
          <div style={{ padding: 18, background: '#f8fafc', borderRadius: 8, border: '1px solid #e2e8f0' }}>
            <span style={{ fontSize: '0.85rem', color: '#64748b' }}>Tỉ lệ hoàn thành</span>
            <h2 style={{ margin: '8px 0 0', color: '#16a34a', fontSize: '28px' }}>{report.completion_rate}%</h2>
            <small style={{ color: '#94a3b8' }}>tiến độ trung bình</small>
          </div>

          {/* Card 3: Điểm trung bình */}
          <div style={{ padding: 18, background: '#f8fafc', borderRadius: 8, border: '1px solid #e2e8f0' }}>
            <span style={{ fontSize: '0.85rem', color: '#64748b' }}>Điểm trung bình bài tập</span>
            <h2 style={{ margin: '8px 0 0', color: '#d97706', fontSize: '28px' }}>{report.average_grade} / 10</h2>
            <small style={{ color: '#94a3b8' }}>tổng hợp từ các bài nộp</small>
          </div>
        </div>
      ) : (
        <p style={{ color: '#64748b', fontStyle: 'italic' }}>Chưa có dữ liệu thống kê cho khoá học này.</p>
      )}
    </div>
  );
}