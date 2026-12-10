import { request } from '../api';

export interface PaginatedResponse<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

// 1. Kiểu dữ liệu Báo cáo vi phạm
export interface ContentReport {
  id: number;
  reporter_id: number;
  reporter_name?: string;
  target_type: 'thread' | 'post' | 'course' | 'lesson';
  target_id: number;
  target_excerpt?: string;
  target_hidden?: boolean;
  reason: string;
  status: 'open' | 'actioned' | 'dismissed';
  created_at?: string;
}

// 2. Kiểu dữ liệu Nhật ký kiểm toán
export interface AuditLog {
  id: number;
  actor_id: number;
  actor_name?: string;
  action: string;
  target_type: string;
  target_id: number;
  created_at: string;
}

// 3. Kiểu dữ liệu Báo cáo theo khoá học (theo schema #73: GET /api/admin/courses)
export interface AdminCourseReportItem {
  id?: number;
  course_id?: number;
  title: string;
  enrolled_count: number;
  completed_count: number;
  completion_rate: number;
  average_score: number | null;
}

export const adminService = {
  // GET /api/admin/content-reports
  getContentReports: async (params?: {
    status?: 'open' | 'actioned' | 'dismissed' | '';
    target_type?: 'thread' | 'post' | 'course' | 'lesson' | '';
  }) => {
    const query = new URLSearchParams();
    if (params?.status) query.append('status', params.status);
    if (params?.target_type) query.append('target_type', params.target_type);

    const queryString = query.toString();
    const res = await request<PaginatedResponse<ContentReport> | ContentReport[]>(
      `/api/admin/content-reports${queryString ? `?${queryString}` : ''}`
    );

    if (res && 'items' in res && Array.isArray(res.items)) {
      return res.items;
    }
    return Array.isArray(res) ? res : [];
  },

  // PATCH /api/admin/content-reports/{report_id}
  resolveContentReport: (reportId: number, status: 'actioned' | 'dismissed') => {
    return request<ContentReport>(`/api/admin/content-reports/${reportId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
  },

  // GET /api/admin/audit-logs
  getAuditLogs: async (params?: {
    actor_id?: number | string;
    action?: string;
    target_type?: string;
    since?: string;
    until?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<AuditLog>> => {
    const query = new URLSearchParams();
    if (params?.actor_id) query.append('actor_id', params.actor_id.toString());
    if (params?.action) query.append('action', params.action);
    if (params?.target_type) query.append('target_type', params.target_type);
    if (params?.since) query.append('since', params.since);
    if (params?.until) query.append('until', params.until);
    if (params?.page) query.append('page', params.page.toString());
    if (params?.page_size) query.append('page_size', params.page_size.toString());

    const queryString = query.toString();
    const res = await request<PaginatedResponse<AuditLog> | AuditLog[]>(
      `/api/admin/audit-logs${queryString ? `?${queryString}` : ''}`
    );

    if (res && 'items' in res && Array.isArray(res.items)) {
      return res;
    }
    const items = Array.isArray(res) ? res : [];
    return {
      items,
      page: params?.page ?? 1,
      page_size: params?.page_size ?? 20,
      total: items.length,
    };
  },

  // GET /api/admin/courses (Schema từ PR #73)
  getCourseReports: async (): Promise<AdminCourseReportItem[]> => {
    const res = await request<PaginatedResponse<AdminCourseReportItem> | AdminCourseReportItem[]>(
      '/api/admin/courses?page_size=100'
    );
    if (res && 'items' in res && Array.isArray(res.items)) {
      return res.items;
    }
    return Array.isArray(res) ? res : [];
  },

// Tổng hợp số liệu thật cho tab Overview của AdminWorkspace
  getOverviewSummary: async (): Promise<{
    usersTotal: number | null;
    coursesTotal: number | null;
    openReportsTotal: number | null;
    recentLogs: AuditLog[];
  }> => {
    const extractTotal = <T,>(res: PaginatedResponse<T> | T[]): number => {
      if (res && 'total' in res && typeof res.total === 'number') {
        return res.total;
      }
      return Array.isArray(res) ? res.length : 0;
    };

    const fetchCoursesTotal = async () => {
      try {
        return await request<PaginatedResponse<unknown> | unknown[]>(
          '/api/admin/courses?page_size=1'
        );
      } catch {
        return await request<PaginatedResponse<unknown> | unknown[]>(
          '/api/courses?page_size=1'
        );
      }
    };

    const [usersRes, coursesRes, reportsRes, logsRes] = await Promise.allSettled([
      request<PaginatedResponse<unknown> | unknown[]>('/api/admin/users?page_size=1'),
      fetchCoursesTotal(),
      request<PaginatedResponse<ContentReport> | ContentReport[]>(
        '/api/admin/content-reports?status=open&page_size=1'
      ),
      adminService.getAuditLogs({ page: 1, page_size: 5 }),
    ]);

    return {
      usersTotal: usersRes.status === 'fulfilled' ? extractTotal(usersRes.value) : null,
      coursesTotal: coursesRes.status === 'fulfilled' ? extractTotal(coursesRes.value) : null,
      openReportsTotal: reportsRes.status === 'fulfilled' ? extractTotal(reportsRes.value) : null,
      recentLogs: logsRes.status === 'fulfilled' ? logsRes.value.items : [],
    };
  },
};