import { useState, useEffect } from 'react';
import { adminService, type AdminCourseReportItem } from '../../services/adminService';
import { Icon } from '../../components/Icon'

export function CourseReport() {
  const [courses, setCourses] = useState<AdminCourseReportItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const fetchReports = async () => {
      setLoading(true);
      setErrorMessage(null);
      try {
        const items = await adminService.getCourseReports();
        setCourses(items);
      } catch (err) {
        setErrorMessage(
          err instanceof Error
            ? err.message
            : 'Failed to load course reports (/api/admin/courses).'
        );
      } finally {
        setLoading(false);
      }
    };

    void fetchReports();
  }, []);

  const totalEnrolled = courses.reduce((sum, c) => sum + (c.enrolled_count || 0), 0);
  const totalCompleted = courses.reduce((sum, c) => sum + (c.completed_count || 0), 0);
  const overallCompletion =
    totalEnrolled > 0 ? ((totalCompleted / totalEnrolled) * 100).toFixed(1) : '0.0';

  return (
    <div style={{ background: 'var(--sheet)', padding: 24, borderRadius: 8, border: '1px solid var(--rule)' }}>
      <h3 style={{ marginTop: 0, marginBottom: 16 }}>Course Performance Reports</h3>

      {errorMessage && (
        <div
          role="alert"
          style={{
            background: 'var(--danger-wash)',
            border: '1px solid var(--danger)',
            color: 'var(--danger-deep)',
            padding: '10px 14px',
            borderRadius: 6,
            marginBottom: 16,
          }}
        >
          <Icon name="alert" /> {errorMessage}
        </div>
      )}

      {loading ? (
        <p style={{ color: 'var(--ink-faint)' }}>Loading course reports...</p>
      ) : courses.length === 0 && !errorMessage ? (
        <p style={{ color: 'var(--ink-faint)', fontStyle: 'italic' }}>No course report data available.</p>
      ) : courses.length > 0 ? (
        <>
          {/* Thẻ tổng quan */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
              gap: 16,
              marginBottom: 24,
            }}
          >
            <div style={{ padding: 16, background: 'var(--sheet-tint)', borderRadius: 8, border: '1px solid var(--rule)' }}>
              <span style={{ fontSize: '0.85rem', color: 'var(--ink-faint)' }}>Total Enrollments</span>
              <h2 style={{ margin: '6px 0 0', color: 'var(--accent)', fontSize: '26px' }}>
                {totalEnrolled}
              </h2>
            </div>
            <div style={{ padding: 16, background: 'var(--sheet-tint)', borderRadius: 8, border: '1px solid var(--rule)' }}>
              <span style={{ fontSize: '0.85rem', color: 'var(--ink-faint)' }}>Total Completions</span>
              <h2 style={{ margin: '6px 0 0', color: 'var(--ok-deep)', fontSize: '26px' }}>
                {totalCompleted}
              </h2>
            </div>
            <div style={{ padding: 16, background: 'var(--sheet-tint)', borderRadius: 8, border: '1px solid var(--rule)' }}>
              <span style={{ fontSize: '0.85rem', color: 'var(--ink-faint)' }}>Avg Completion Rate</span>
              <h2 style={{ margin: '6px 0 0', color: 'var(--warn)', fontSize: '26px' }}>
                {overallCompletion}%
              </h2>
            </div>
          </div>

          {/* Bảng chi tiết theo từng khoá học */}
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
            <thead>
              <tr
                style={{
                  background: 'var(--sheet-tint)',
                  borderBottom: '2px solid var(--rule)',
                  color: 'var(--ink-soft)',
                  fontSize: '0.875rem',
                }}
              >
                <th style={{ padding: '12px' }}>Course Title</th>
                <th style={{ padding: '12px', textAlign: 'right' }}>Enrolled</th>
                <th style={{ padding: '12px', textAlign: 'right' }}>Completed</th>
                <th style={{ padding: '12px', textAlign: 'right' }}>Completion Rate</th>
                <th style={{ padding: '12px', textAlign: 'right' }}>Average Score</th>
              </tr>
            </thead>
            <tbody>
              {courses.map((course, idx) => (
                <tr key={course.course_id || course.id || idx} style={{ borderBottom: '1px solid var(--sheet-sunk)' }}>
                  <td style={{ padding: '12px', fontWeight: 500 }}>{course.title}</td>
                  <td style={{ padding: '12px', textAlign: 'right' }}>{course.enrolled_count}</td>
                  <td style={{ padding: '12px', textAlign: 'right' }}>{course.completed_count}</td>
                  <td style={{ padding: '12px', textAlign: 'right' }}>
                    {((course.completion_rate ?? 0) * 100).toFixed(1)}%
                  </td>
                  <td style={{ padding: '12px', textAlign: 'right', fontWeight: 500 }}>
                    {course.average_score !== null && course.average_score !== undefined
                      ? `${course.average_score}%`
                      : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
    </div>
  );
}