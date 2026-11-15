import { useState, useEffect, useRef } from 'react';
import { notificationService, type NotificationItem } from '../services/notificationService';

export function NotificationBell() {
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [isOpen, setIsOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Tải danh sách thông báo
  const fetchNotifications = async () => {
    try {
      setLoading(true);
      const data: any = await notificationService.getMyNotifications();
      
      // Trích xuất mảng an toàn dù backend trả về mảng trực tiếp hay { notifications: [] } hay { items: [] }
      const list: NotificationItem[] = Array.isArray(data)
        ? data
        : Array.isArray(data?.notifications)
        ? data.notifications
        : Array.isArray(data?.items)
        ? data.items
        : Array.isArray(data?.data)
        ? data.data
        : [];

      setNotifications(list);

      // Ưu tiên lấy unread_count từ backend nếu có, nếu không thì tự đếm từ danh sách
      const count = typeof data?.unread_count === 'number'
        ? data.unread_count
        : list.filter((n) => !n.is_read).length;

      setUnreadCount(count);
    } catch (err) {
      console.error('Không thể tải thông báo:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNotifications();

    // Click ra ngoài thì đóng dropdown
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Xử lý khi click vào 1 thông báo
  const handleItemClick = async (notif: NotificationItem) => {
    // 1. Đánh dấu đã đọc nếu chưa đọc
    if (!notif.is_read) {
      try {
        await notificationService.markAsRead(notif.id);
        setNotifications((prev) =>
          prev.map((item) => (item.id === notif.id ? { ...item, is_read: true } : item))
        );
        setUnreadCount((count) => Math.max(0, count - 1));
      } catch (err) {
        console.error('Lỗi đánh dấu đã đọc:', err);
      }
    }

    // 2. Điều hướng theo quy định đường dẫn trong ảnh PR #68:
    // - Bài học: /courses/{id}/lessons/{id}
    // - Quiz: /courses/{id}/quiz/{id}
    // - Assignment: /courses/{id}/assignments/{id}
    if (notif.link_url) {
      window.location.href = notif.link_url;
    } else if (notif.course_id && notif.target_id) {
      if (notif.type === 'deadline') {
        window.location.href = `/courses/${notif.course_id}/assignments/${notif.target_id}`;
      } else if (notif.type === 'new_content') {
        window.location.href = `/courses/${notif.course_id}/lessons/${notif.target_id}`;
      }
    }
  };

  return (
    <div style={{ position: 'relative' }} ref={dropdownRef}>
      {/* Nút Chuông có Badge */}
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        style={{
          position: 'relative',
          background: 'none',
          border: 'none',
          fontSize: '1.25rem',
          cursor: 'pointer',
          padding: '6px 10px',
          borderRadius: '50%',
        }}
      >
        🔔
        {unreadCount > 0 && (
          <span
            style={{
              position: 'absolute',
              top: 0,
              right: 2,
              background: '#ef4444',
              color: '#fff',
              fontSize: '0.7rem',
              fontWeight: 'bold',
              borderRadius: '10px',
              padding: '2px 6px',
              minWidth: '16px',
              textAlign: 'center',
            }}
          >
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>

      {/* Popover Menu thông báo */}
      {isOpen && (
        <div
          style={{
            position: 'absolute',
            right: 0,
            top: '40px',
            width: 340,
            maxHeight: 420,
            overflowY: 'auto',
            background: '#ffffff',
            boxShadow: '0 4px 16px rgba(0,0,0,0.15)',
            borderRadius: 8,
            border: '1px solid #e2e8f0',
            zIndex: 1000,
          }}
        >
          <div
            style={{
              padding: '12px 16px',
              borderBottom: '1px solid #f1f5f9',
              fontWeight: 'bold',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <span>Thông báo</span>
            {unreadCount > 0 && (
              <span style={{ fontSize: '0.8rem', color: '#2563eb', fontWeight: 'normal' }}>
                {unreadCount} chưa đọc
              </span>
            )}
          </div>

          {loading ? (
            <p style={{ padding: 16, margin: 0, color: '#64748b', fontSize: '0.9rem' }}>Đang tải...</p>
          ) : !notifications || notifications.length === 0 ? (
            <p style={{ padding: 16, margin: 0, color: '#64748b', fontSize: '0.9rem', fontStyle: 'italic' }}>
              Bạn không có thông báo nào.
            </p>
          ) : (
            Array.isArray(notifications) && notifications.map((item) => (
              <div
                key={item.id}
                onClick={() => handleItemClick(item)}
                style={{
                  padding: '12px 16px',
                  borderBottom: '1px solid #f8fafc',
                  background: item.is_read ? '#ffffff' : '#f0f9ff',
                  cursor: 'pointer',
                  transition: 'background 0.2s',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <strong style={{ fontSize: '0.85rem', color: item.is_read ? '#334155' : '#0369a1' }}>
                    {item.title}
                  </strong>
                  <span style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
                    {new Date(item.created_at).toLocaleDateString('vi-VN')}
                  </span>
                </div>
                <div style={{ fontSize: '0.82rem', color: '#475569', lineHeight: 1.4 }}>
                  {item.message}
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}