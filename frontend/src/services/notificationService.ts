import { request } from '../api';

export interface NotificationItem {
  id: number;
  user_id: number;
  title: string;
  message: string;
  type: 'deadline' | 'new_content' | 'report_resolved' | 'reply' | 'result';
  is_read: boolean;
  link_url?: string;
  course_id?: number;
  target_id?: number;
  created_at: string;
}

export const notificationService = {
  // 1. GET /api/me/notifications
  // Tự động nhận danh sách mới nhất (-created_at, -id)
  getMyNotifications: (unreadOnly?: boolean) => {
    const qs = unreadOnly ? '?unread=true' : '';
    return request<NotificationItem[]>(`/api/me/notifications${qs}`);
  },

  // 2. POST /api/notifications/{id}/read
  markAsRead: (notificationId: number) => {
    return request<{ success: boolean }>(`/api/notifications/${notificationId}/read`, {
      method: 'POST',
    });
  },

  // 3. POST /api/content-reports (Báo cáo thread, post, course, lesson)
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