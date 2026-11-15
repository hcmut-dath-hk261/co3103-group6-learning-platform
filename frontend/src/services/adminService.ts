import { request } from '../api'; // Hàm request dùng chung có gắn token

// 1. Kiểu dữ liệu Báo cáo vi phạm (#68)
export interface ContentReport {
  id: number;
  reporter_id: number;
  reporter_name?: string;
  target_type: 'thread' | 'post' | 'course' | 'lesson';
  target_id: number;
  reason: string;
  status: 'pending' | 'actioned' | 'dismissed';
  target_excerpt?: string; // Đoạn trích nội dung bị báo cáo
  target_hidden?: boolean;  // Trạng thái đã ẩn chưa
  created_at: string;
}

// 2. Kiểu dữ liệu Nhật ký kiểm toán (#68)
export interface AuditLog {
  id: number;
  actor_id: number;
  actor_name?: string;
  action: string;          // Ví dụ: report.resolve
  target_type: string;     // Ví dụ: content_report, course, user...
  target_id: number;
  created_at: string;
}

export const adminService = {
  // GET /api/admin/content-reports (Lọc status, target_type)
  getContentReports: (params?: {
    status?: 'pending' | 'actioned' | 'dismissed' | '';
    target_type?: 'thread' | 'post' | 'course' | 'lesson' | '';
  }) => {
    const query = new URLSearchParams();
    if (params?.status) query.append('status', params.status);
    if (params?.target_type) query.append('target_type', params.target_type);
    
    const queryString = query.toString();
    return request<ContentReport[]>(`/api/admin/content-reports${queryString ? `?${queryString}` : ''}`);
  },

  // PATCH /api/admin/content-reports/{report_id}
  // actioned: ẩn thread/post, gỡ xuất bản khoá học
  // dismissed: giữ nguyên
  resolveContentReport: (reportId: number, action: 'actioned' | 'dismissed') => {
    return request<ContentReport>(`/api/admin/content-reports/${reportId}`, {
      method: 'PATCH',
      body: JSON.stringify({ action }),
    });
  },

  // GET /api/admin/audit-logs (Lọc actor_id, action, target_type, since, until)
  getAuditLogs: (params?: {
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
    return request<AuditLog[]>(`/api/admin/audit-logs${queryString ? `?${queryString}` : ''}`);
  },
};