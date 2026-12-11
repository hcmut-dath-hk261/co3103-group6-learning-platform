import { useState, useEffect, useRef } from 'react';
import { notificationService, type NotificationItem } from '../services/notificationService';
import { useRouter } from '../router';
import { formatDate } from '../format'
import { Icon } from './Icon'

export function NotificationBell() {
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [isOpen, setIsOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const { navigate } = useRouter();

  // Tải danh sách thông báo qua notificationService (đã đọc chuẩn res.items)
  const fetchNotifications = async () => {
    try {
      setLoading(true);
      const list = await notificationService.getMyNotifications();
      setNotifications(list);

      // Backend quy định: read_at === null là CHƯA ĐỌC
      const count = list.filter((n) => n.read_at === null).length;
      setUnreadCount(count);
    } catch (err) {
      console.error('Failed to load notifications:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNotifications();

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
    // 1. Đánh dấu đã đọc nếu read_at === null
    if (notif.read_at === null) {
      try {
        await notificationService.markAsRead(notif.id);
        const nowIso = new Date().toISOString();
        setNotifications((prev) =>
          prev.map((item) => (item.id === notif.id ? { ...item, read_at: nowIso } : item))
        );
        setUnreadCount((count) => Math.max(0, count - 1));
      } catch (err) {
        console.error('Failed to mark notification as read:', err);
      }
    }

    // 2. Điều hướng theo trường `link` của backend
    setIsOpen(false);
    if (notif.link) {
      navigate(notif.link);
    }
  };

  return (
    <div style={{ position: 'relative' }} ref={dropdownRef}>
      {/* Nút Chuông có Badge */}
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        aria-label={`Notifications (${unreadCount} unread)`}
        aria-expanded={isOpen}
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
        <Icon name="bell" size={18} />
        {unreadCount > 0 && (
          <span
            style={{
              position: 'absolute',
              top: 0,
              right: 2,
              background: 'var(--danger)',
              color: 'var(--sheet)',
              fontSize: '0.7rem',
              fontWeight: 'bold',
              borderRadius: 'var(--radius-m)',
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
          role="region"
          aria-label="Notifications list"
          style={{
            position: 'absolute',
            right: 0,
            top: '40px',
            width: 340,
            maxHeight: 420,
            overflowY: 'auto',
            background: 'var(--sheet)',
            boxShadow: '0 4px 16px rgba(0,0,0,0.15)',
            borderRadius: 8,
            border: '1px solid var(--rule)',
            zIndex: 1000,
          }}
        >
          <div
            style={{
              padding: '12px 16px',
              borderBottom: '1px solid var(--sheet-sunk)',
              fontWeight: 'bold',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <span>Notifications</span>
            {unreadCount > 0 && (
              <span style={{ fontSize: '0.8rem', color: 'var(--accent)', fontWeight: 'normal' }}>
                {unreadCount} unread
              </span>
            )}
          </div>

          {loading ? (
            <p style={{ padding: 16, margin: 0, color: 'var(--ink-faint)', fontSize: '0.9rem' }}>Loading...</p>
          ) : !notifications || notifications.length === 0 ? (
            <p style={{ padding: 16, margin: 0, color: 'var(--ink-faint)', fontSize: '0.9rem', fontStyle: 'italic' }}>
              You have no notifications.
            </p>
          ) : (
            notifications.map((item) => {
              const isUnread = item.read_at === null;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleItemClick(item)}
                  style={{
                    width: '100%',
                    textAlign: 'left',
                    border: 'none',
                    padding: '12px 16px',
                    borderBottom: '1px solid var(--sheet-tint)',
                    background: isUnread ? 'var(--sheet-tint)' : 'var(--sheet)',
                    cursor: 'pointer',
                    display: 'block',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                    <strong
                      style={{
                        fontSize: '0.8rem',
                        color: isUnread ? 'var(--accent-deep)' : 'var(--ink-faint)',
                        textTransform: 'uppercase',
                      }}
                    >
                      {item.kind.replace(/_/g, ' ')}
                    </strong>
                    <span style={{ fontSize: '0.75rem', color: 'var(--ink-ghost)' }}>
                      {formatDate(item.created_at)}
                    </span>
                  </div>
                  <div
                    style={{
                      fontSize: '0.85rem',
                      color: isUnread ? 'var(--ink)' : 'var(--ink-soft)',
                      fontWeight: isUnread ? 500 : 400,
                      lineHeight: 1.4,
                    }}
                  >
                    {item.body}
                  </div>
                </button>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}