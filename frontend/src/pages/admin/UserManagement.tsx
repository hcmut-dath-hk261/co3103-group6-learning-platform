import { useState, useEffect } from 'react';
import { request } from '../../api';

interface AdminUser {
  id: number;
  email: string;
  name?: string;
  full_name?: string;
  role: 'student' | 'instructor' | 'admin';
  status?: 'active' | 'locked' | 'inactive';
  is_active?: boolean;
  created_at?: string;
}

export function UserManagement() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchUsers = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const query = new URLSearchParams();
      if (search) query.append('q', search);
      if (roleFilter) query.append('role', roleFilter);
      if (statusFilter) query.append('status', statusFilter);

      const qs = query.toString();
      const res: any = await request(`/api/admin/users${qs ? `?${qs}` : ''}`);
      
      // Trích xuất an toàn dù backend trả về mảng hay bọc trong { items: [] } / { users: [] }
      const list = Array.isArray(res)
        ? res
        : Array.isArray(res?.users)
        ? res.users
        : Array.isArray(res?.items)
        ? res.items
        : Array.isArray(res?.data)
        ? res.data
        : [];

      setUsers(list);
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi tải danh sách người dùng');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, [roleFilter, statusFilter]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    fetchUsers();
  };

  // Khoá / Mở khoá người dùng
  const handleToggleLock = async (user: AdminUser) => {
    const isCurrentlyLocked = user.status === 'locked' || user.is_active === false;
    const actionText = isCurrentlyLocked ? 'MỞ KHOÁ' : 'KHOÁ';
    if (!confirm(`Bạn có chắc muốn ${actionText} tài khoản ${user.email}?`)) return;

    try {
      setErrorMessage(null);
      await request(`/api/admin/users/${user.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          is_active: isCurrentlyLocked,
          status: isCurrentlyLocked ? 'active' : 'locked',
        }),
      });
      alert(`Đã ${actionText} thành công!`);
      fetchUsers();
    } catch (err: any) {
      setErrorMessage(err.message || `Lỗi khi ${actionText}`);
    }
  };

  // Đổi vai trò (role)
  const handleChangeRole = async (userId: number, newRole: string) => {
    try {
      setErrorMessage(null);
      await request(`/api/admin/users/${userId}`, {
        method: 'PATCH',
        body: JSON.stringify({ role: newRole }),
      });
      alert('Đã cập nhật vai trò người dùng!');
      fetchUsers();
    } catch (err: any) {
      setErrorMessage(err.message || 'Lỗi khi cập nhật vai trò');
    }
  };

  return (
    <div style={{ background: '#fff', borderRadius: 8, padding: 20, border: '1px solid #e2e8f0' }}>
      <h3 style={{ marginTop: 0, marginBottom: 16 }}>Quản trị người dùng</h3>

      {errorMessage && (
        <div style={{ background: '#fee2e2', border: '1px solid #ef4444', color: '#b91c1c', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}>
          ⚠️ {errorMessage}
        </div>
      )}

      {/* Bộ lọc và Tìm kiếm */}
      <form onSubmit={handleSearchSubmit} style={{ display: 'flex', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
        <input
          type="text"
          placeholder="Tìm theo email hoặc tên..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ padding: '6px 12px', border: '1px solid #cbd5e1', borderRadius: 4, width: 260 }}
        />
        <button
          type="submit"
          style={{ background: '#0284c7', color: '#fff', border: 'none', padding: '6px 14px', borderRadius: 4, cursor: 'pointer' }}
        >
          Tìm kiếm
        </button>

        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          style={{ padding: '6px 10px', borderRadius: 4, border: '1px solid #cbd5e1' }}
        >
          <option value="">Tất cả vai trò</option>
          <option value="student">Học viên (Student)</option>
          <option value="instructor">Giảng viên (Instructor)</option>
          <option value="admin">Quản trị viên (Admin)</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          style={{ padding: '6px 10px', borderRadius: 4, border: '1px solid #cbd5e1' }}
        >
          <option value="">Tất cả trạng thái</option>
          <option value="active">Đang hoạt động</option>
          <option value="locked">Bị khoá</option>
        </select>
      </form>

      {/* Bảng danh sách người dùng */}
      {loading ? (
        <p style={{ color: '#64748b' }}>Đang tải danh sách người dùng...</p>
      ) : !users || users.length === 0 ? (
        <p style={{ color: '#64748b', fontStyle: 'italic' }}>Không tìm thấy người dùng phù hợp.</p>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
          <thead>
            <tr style={{ background: '#f8fafc', borderBottom: '2px solid #e2e8f0', color: '#475569', fontSize: '0.9rem' }}>
              <th style={{ padding: '10px 12px' }}>Họ tên</th>
              <th style={{ padding: '10px 12px' }}>Email</th>
              <th style={{ padding: '10px 12px' }}>Vai trò</th>
              <th style={{ padding: '10px 12px' }}>Trạng thái</th>
              <th style={{ padding: '10px 12px', textAlign: 'center' }}>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {Array.isArray(users) && users.map((u) => {
              const isLocked = u.status === 'locked' || u.is_active === false;
              return (
                <tr key={u.id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                  <td style={{ padding: '12px', fontWeight: 500 }}>{u.full_name || u.name || 'Chưa đặt tên'}</td>
                  <td style={{ padding: '12px', color: '#64748b' }}>{u.email}</td>
                  <td style={{ padding: '12px' }}>
                    <select
                      value={u.role}
                      onChange={(e) => handleChangeRole(u.id, e.target.value)}
                      style={{ padding: '4px 8px', borderRadius: 4, border: '1px solid #cbd5e1', fontSize: '0.85rem' }}
                    >
                      <option value="student">student</option>
                      <option value="instructor">instructor</option>
                      <option value="admin">admin</option>
                    </select>
                  </td>
                  <td style={{ padding: '12px' }}>
                    <span style={{
                      padding: '3px 8px',
                      borderRadius: 4,
                      fontSize: '0.8rem',
                      fontWeight: 'bold',
                      background: isLocked ? '#fee2e2' : '#dcfce7',
                      color: isLocked ? '#b91c1c' : '#15803d',
                    }}>
                      {isLocked ? 'ĐÃ KHOÁ' : 'HOẠT ĐỘNG'}
                    </span>
                  </td>
                  <td style={{ padding: '12px', textAlign: 'center' }}>
                    <button
                      type="button"
                      onClick={() => handleToggleLock(u)}
                      style={{
                        background: isLocked ? '#10b981' : '#ef4444',
                        color: '#fff',
                        border: 'none',
                        padding: '4px 10px',
                        borderRadius: 4,
                        cursor: 'pointer',
                        fontSize: '0.85rem',
                      }}
                    >
                      {isLocked ? 'Mở khoá' : 'Khoá'}
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}