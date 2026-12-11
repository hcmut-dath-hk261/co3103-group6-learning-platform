import { useState, useEffect } from 'react';
import { request } from '../../api';
import Button from '../../components/Button'
import Modal from '../../components/Modal'
import { Notice } from '../../components/Notice';

export type UserRole = 'learner' | 'instructor' | 'admin';
export type UserStatus = 'active' | 'suspended';

export interface AdminUser {
  id: number;
  email: string;
  name?: string;
  full_name?: string;
  role: UserRole;
  status: UserStatus;
  created_at?: string;
}

/** currentUserId marks the signed-in admin's own row, which the backend will not let them change. */
export function UserManagement({ currentUserId }: { currentUserId?: number } = {}) {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const fetchUsers = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const query = new URLSearchParams();
      query.append('page_size', '100');
      if (search.trim()) query.append('q', search.trim());
      if (roleFilter) query.append('role', roleFilter);
      if (statusFilter) query.append('status', statusFilter);

      const qs = query.toString();
      const res: any = await request(`/api/admin/users${qs ? `?${qs}` : ''}`);

      const list = Array.isArray(res?.items) ? res.items : Array.isArray(res) ? res : [];
      setUsers(list);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to load users list.');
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

  const [pendingSuspend, setPendingSuspend] = useState<AdminUser | null>(null);

  const handleToggleSuspend = async (user: AdminUser) => {
    const isCurrentlySuspended = user.status === 'suspended';
    const newStatus: UserStatus = isCurrentlySuspended ? 'active' : 'suspended';
    const actionLabel = isCurrentlySuspended ? 'activated' : 'suspended';

    try {
      setErrorMessage(null);
      setSuccessMessage(null);

      await request(`/api/admin/users/${user.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status: newStatus }),
      });

      setSuccessMessage(`User "${user.email}" has been successfully ${actionLabel}.`);
      fetchUsers();
    } catch (err: any) {
      setErrorMessage(err.message || `Failed to update status for user ${user.email}.`);
    }
  };

  const handleChangeRole = async (userId: number, newRole: UserRole) => {
    try {
      setErrorMessage(null);
      setSuccessMessage(null);

      await request(`/api/admin/users/${userId}`, {
        method: 'PATCH',
        body: JSON.stringify({ role: newRole }),
      });

      setSuccessMessage('User role updated successfully.');
      fetchUsers();
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to update user role.');
    }
  };

  return (
    <div style={{ background: 'var(--sheet)', borderRadius: 8, padding: 24, border: '1px solid var(--rule)' }}>

      {/* Thông báo lỗi inline */}
      {errorMessage && (
        <Notice tone="error">{errorMessage}</Notice>
      )}

      {/* Thông báo thành công inline (thay thế cho alert) */}
      {successMessage && (
        <Notice tone="success">{successMessage}</Notice>
      )}

      {/* Bộ lọc và Tìm kiếm */}
      <form onSubmit={handleSearchSubmit} style={{ display: 'flex', gap: 12, marginBottom: 20, flexWrap: 'wrap' }}>
        <input
          type="text"
          placeholder="Search by email or name..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label="Search users"
          style={{ padding: '8px 12px', border: '1px solid var(--rule-strong)', borderRadius: 6, width: 280 }}
        />
        <button
          type="submit"
          style={{ background: 'var(--accent-deep)', color: 'var(--sheet)', border: 'none', padding: '8px 16px', borderRadius: 6, cursor: 'pointer', fontWeight: 500 }}
        >
          Search
        </button>

        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          aria-label="Filter by role"
          style={{ padding: '8px 12px', borderRadius: 6, border: '1px solid var(--rule-strong)', background: 'var(--sheet)' }}
        >
          <option value="">All Roles</option>
          <option value="learner">Learner</option>
          <option value="instructor">Instructor</option>
          <option value="admin">Admin</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by status"
          style={{ padding: '8px 12px', borderRadius: 6, border: '1px solid var(--rule-strong)', background: 'var(--sheet)' }}
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
        </select>
      </form>

      {/* Danh sách người dùng */}
      {loading ? (
        <p style={{ color: 'var(--ink-faint)' }}>Loading users...</p>
      ) : !users || users.length === 0 ? (
        <p style={{ color: 'var(--ink-faint)', fontStyle: 'italic' }}>No matching users found.</p>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
          <thead>
            <tr style={{ background: 'var(--sheet-tint)', borderBottom: '2px solid var(--rule)', color: 'var(--ink-soft)', fontSize: '0.875rem' }}>
              <th style={{ padding: '12px' }}>Name</th>
              <th style={{ padding: '12px' }}>Email</th>
              <th style={{ padding: '12px' }}>Role</th>
              <th style={{ padding: '12px' }}>Status</th>
              <th style={{ padding: '12px', textAlign: 'center' }}>Action</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => {
              const isSuspended = u.status === 'suspended';
              const isSelf = u.id === currentUserId;
              return (
                <tr key={u.id} style={{ borderBottom: '1px solid var(--sheet-sunk)' }}>
                  <td style={{ padding: '12px', fontWeight: 500 }}>{u.full_name || u.name || 'Unnamed'}</td>
                  <td style={{ padding: '12px', color: 'var(--ink-faint)' }}>{u.email}</td>
                  <td style={{ padding: '12px' }}>
                    <select
                      value={u.role}
                      disabled={isSelf}
                      title={isSelf ? 'You cannot change your own role' : undefined}
                      onChange={(e) => handleChangeRole(u.id, e.target.value as UserRole)}
                      aria-label={`Change role for ${u.email}`}
                      style={{ padding: '4px 8px', borderRadius: 4, border: '1px solid var(--rule-strong)', fontSize: '0.85rem' }}
                    >
                      <option value="learner">learner</option>
                      <option value="instructor">instructor</option>
                      <option value="admin">admin</option>
                    </select>
                  </td>
                  <td style={{ padding: '12px' }}>
                    <span style={{
                      padding: '4px 8px',
                      borderRadius: 4,
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      background: isSuspended ? 'var(--danger-wash)' : 'var(--ok-wash)',
                      color: isSuspended ? 'var(--danger-deep)' : 'var(--ok-deep)',
                      textTransform: 'uppercase',
                    }}>
                      {u.status || 'ACTIVE'}
                    </span>
                  </td>
                  <td style={{ padding: '12px', textAlign: 'center' }}>
                    {isSelf ? (
                      <span style={{ color: 'var(--ink-faint)', fontSize: '0.8rem' }}>You</span>
                    ) : isSuspended ? (
                      <Button size="sm" variant="secondary" onClick={() => handleToggleSuspend(u)} ariaLabel={`Activate ${u.full_name}`}>Activate</Button>
                    ) : (
                      <Button size="sm" variant="dangerQuiet" onClick={() => setPendingSuspend(u)} ariaLabel={`Suspend ${u.full_name}`}>Suspend</Button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      <Modal
        isOpen={pendingSuspend !== null}
        onClose={() => setPendingSuspend(null)}
        onConfirm={() => { if (pendingSuspend) void handleToggleSuspend(pendingSuspend); setPendingSuspend(null); }}
        title="Suspend this account?"
        confirmText="Suspend account"
        variant="danger"
      >
        <p>{pendingSuspend?.full_name} ({pendingSuspend?.email}) will be signed out and cannot sign in until an administrator activates the account again. The action is recorded in the audit log.</p>
      </Modal>
    </div>
  );
}