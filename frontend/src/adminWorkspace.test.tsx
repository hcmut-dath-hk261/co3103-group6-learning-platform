import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import * as api from './api';
import { UserManagement } from './pages/admin/UserManagement';
import { ContentReports } from './pages/admin/ContentReports';
import { SubmissionGrading } from './pages/instructor/SubmissionGrading';

vi.mock('./api', async () => {
  const actual = await vi.importActual<typeof import('./api')>('./api');
  return {
    ...actual,
    request: vi.fn(),
  };
});

describe('Admin and Instructor Workspace', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // Test 1: Luồng khoá / mở người dùng
  it('suspends an active user when toggle button is clicked', async () => {
    const mockUser = {
      id: 42,
      email: 'learner@example.com',
      full_name: 'Learner User',
      role: 'learner',
      status: 'active',
      created_at: '2025-01-01T00:00:00Z',
    };

    (api.request as any).mockImplementation((url: string, options?: RequestInit) => {
      if (url.includes('/api/admin/users') && (!options || !options.method || options.method === 'GET')) {
        return Promise.resolve({
          items: [mockUser],
          total: 1,
          page: 1,
          page_size: 100,
        });
      }
      if (url === '/api/admin/users/42' && options?.method === 'PATCH') {
        return Promise.resolve({
          ...mockUser,
          status: 'suspended',
        });
      }
      return Promise.resolve({});
    });

    render(<UserManagement />);

    // Đã đổi đúng thành learner@example.com
    await waitFor(() => {
      expect(screen.getByText('learner@example.com')).toBeInTheDocument();
    });

    const suspendBtn = screen.getByRole('button', { name: /suspend/i });
    fireEvent.click(suspendBtn);

    // Suspending is destructive, so nothing is sent until the admin confirms in the dialog.
    expect(api.request).not.toHaveBeenCalledWith('/api/admin/users/42', expect.objectContaining({ method: 'PATCH' }));
    fireEvent.click(screen.getByRole('button', { name: 'Suspend account' }));

    await waitFor(() => {
      expect(api.request).toHaveBeenCalledWith(
        '/api/admin/users/42',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ status: 'suspended' }),
        })
      );
    });
  });

  // Test 2: Luồng xử lý báo cáo vi phạm
  it('resolves an open content report', async () => {
    const mockReport = {
      id: 99,
      reporter_id: 1,
      target_type: 'post',
      target_id: 301,
      reason: 'Spam promotional link',
      status: 'open',
      resolved_by_id: null,
      resolved_at: null,
      created_at: '2025-02-01T00:00:00Z',
    };

    (api.request as any).mockImplementation((url: string, options?: RequestInit) => {
      if (url.includes('/api/admin/content-reports') && (!options || !options.method || options.method === 'GET')) {
        return Promise.resolve({
          items: [mockReport],
          total: 1,
          page: 1,
          page_size: 20,
        });
      }
      if (url === '/api/admin/content-reports/99' && options?.method === 'PATCH') {
        return Promise.resolve({
          ...mockReport,
          status: 'dismissed',
          resolved_by_id: 2,
          resolved_at: '2025-02-01T01:00:00Z',
        });
      }
      return Promise.resolve({});
    });

    render(<ContentReports />);

    await waitFor(() => {
      expect(screen.getByText(/Spam promotional link/i)).toBeInTheDocument();
    });

    const dismissBtn = screen.getAllByRole('button').find((btn) =>
      /dismiss|action|resolve/i.test(btn.textContent || '')
    );
    expect(dismissBtn).toBeDefined();

    if (dismissBtn) {
      fireEvent.click(dismissBtn);
      await waitFor(() => {
        expect(api.request).toHaveBeenCalledWith(
          '/api/admin/content-reports/99',
          expect.objectContaining({ method: 'PATCH' })
        );
      });
    }
  });

  // Test 3: Luồng chấm bài nộp của học viên
  it('submits grade and feedback for a student attempt', async () => {
    const mockAttempt = {
      id: 105,
      assessment_id: 5,
      user_id: 8,
      learner_id: 8,
      learner_name: 'Learner User',
      learner_email: 'learner@example.com',
      status: 'submitted',
      score: null,
      max_score: 10,
      feedback: '',
      submitted_at: '2025-03-01T10:00:00Z',
      file_name: 'solution.pdf',
    };

    (api.request as any).mockImplementation((url: string, options?: RequestInit) => {
      // Mock cả khi getAssessmentAttempts trả mảng hoặc object có items
      if (url.includes('/attempts') && (!options || !options.method || options.method === 'GET')) {
        return Promise.resolve({
          items: [mockAttempt],
          total: 1,
        });
      }
      if (url === '/api/attempts/105/grade' && options?.method === 'POST') {
        return Promise.resolve({
          ...mockAttempt,
          status: 'graded',
          score: 9.0,
          feedback: 'Excellent work!',
        });
      }
      return Promise.resolve({});
    });

    render(<SubmissionGrading assessmentId={5} />);

    // Kiểm tra đúng tên 'Learner User'
    await waitFor(() => {
      expect(screen.getByText('Learner User')).toBeInTheDocument();
    });

    const scoreInput = screen.getByLabelText(/^score for attempt 105$/i);
    fireEvent.change(scoreInput, { target: { value: '9' } });

    const feedbackInput = screen.getByLabelText(/feedback for attempt 105/i);
    fireEvent.change(feedbackInput, { target: { value: 'Excellent work!' } });

    const saveBtn = screen.getByRole('button', { name: /save grade/i });
    fireEvent.click(saveBtn);

    await waitFor(() => {
      expect(api.request).toHaveBeenCalledWith(
        '/api/attempts/105/grade',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            score: 9,
            max_score: 10,
            feedback: 'Excellent work!',
          }),
        })
      );
    });
  });
});