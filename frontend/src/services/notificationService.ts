import { request } from '../api';

export interface NotificationItem {
  id: number;
  user_id?: number;
  kind: string;
  body: string;
  link?: string | null;
  read_at: string | null;
  created_at: string;

  // Trường tương thích phụ (tránh gãy code cũ nếu còn gọi)
  is_read?: boolean;
  message?: string;
  link_url?: string;
  type?: string;
}

export const notificationService = {
  // 1. GET /api/me/notifications (đọc chuẩn trường items của trang phân trang)
  getMyNotifications: async (unreadOnly?: boolean) => {
    const qs = unreadOnly ? '?unread=true' : '';
    const res: any = await request(`/api/me/notifications${qs}`);

    // Đọc trường items của trang
    const list: any[] = Array.isArray(res?.items) ? res.items : Array.isArray(res) ? res : [];

    // Chuẩn hóa dữ liệu để NotificationBell đọc mượt mà
    return list.map((item) => ({
      ...item,
      // Đảm bảo tương thích cả 2 cách đọc
      body: item.body || item.message || '',
      message: item.body || item.message || '',
      link: item.link || item.link_url || '',
      link_url: item.link || item.link_url || '',
      kind: item.kind || item.type || 'info',
      type: item.kind || item.type || 'info',
      read_at: item.read_at ?? (item.is_read ? item.created_at : null),
      is_read: item.read_at !== null,
    })) as NotificationItem[];
  },

  // 2. POST /api/notifications/{id}/read
  markAsRead: (notificationId: number) => {
    return request<{ success: boolean }>(`/api/notifications/${notificationId}/read`, {
      method: 'POST',
    });
  },

  // 3. POST /api/content-reports
  reportContent: (data: {
    target_type: 'thread' | 'post' | 'course' | 'lesson';
    target_id: number;
    reason: string;
  }) => {
    return request('/api/content-reports', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },
};