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
  }) => {
    const query = new URLSearchParams();
    if (params?.actor_id) query.append('actor_id', params.actor_id.toString());
    if (params?.action) query.append('action', params.action);
    if (params?.target_type) query.append('target_type', params.target_type);
    if (params?.since) query.append('since', params.since);
    if (params?.until) query.append('until', params.until);

    const queryString = query.toString();
    const res = await request<PaginatedResponse<AuditLog> | AuditLog[]>(
      `/api/admin/audit-logs${queryString ? `?${queryString}` : ''}`
    );

    if (res && 'items' in res && Array.isArray(res.items)) {
      return res.items;
    }
    return Array.isArray(res) ? res : [];
  },

  // GET /api/admin/courses (Schema từ PR #73)
  getCourseReports: async (): Promise<AdminCourseReportItem[]> => {
    const res = await request<PaginatedResponse<AdminCourseReportItem> | AdminCourseReportItem[]>(
      '/api/admin/courses'
    );
    if (res && 'items' in res && Array.isArray(res.items)) {
      return res.items;
    }
    return Array.isArray(res) ? res : [];
  },
};