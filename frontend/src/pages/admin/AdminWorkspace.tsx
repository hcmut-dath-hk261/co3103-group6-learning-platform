import { useState } from 'react';
import { useRouter } from '../../router';
import { useAuth } from '../../auth';
import { NotificationBell } from '../../components/NotificationBell';
import { UserManagement } from './UserManagement';
import { ContentReports } from './ContentReports';
import { AuditLogs } from './AuditLogs';
import styles from './AdminWorkspace.module.css';

export function AdminWorkspace() {
  const { navigate } = useRouter();
  const { user, signOut } = useAuth();

  // 4 Tab chuẩn theo đúng bản vẽ Figma của Admin
  const [activeTab, setActiveTab] = useState<'overview' | 'users' | 'reports' | 'audit'>('overview');

  const adminName = user?.full_name || 'Alex Wilson';
  const avatarText = adminName
    .split(' ')
    .map((w) => w[0])
    .join('')
    .substring(0, 2)
    .toUpperCase() || 'AW';

  const handleSignOut = async () => {
    if (signOut) {
      await signOut();
    } else {
      localStorage.removeItem('co3103.auth.session');
    }
    navigate('/login');
  };

  return (
    <div className={styles.shell}>
      {/* 1. THANH TOP NAVBAR CHUẨN CỦA QUẢN TRỊ VIÊN */}
      <header className={styles.header}>
        <div 
          className={styles.brand} 
          onClick={() => setActiveTab('overview')}
        >
          <span className={styles.brandMark}>C</span>
          <span>CO3103 · Group 6</span>
        </div>

        {/* Taskbar: Chỉ chuyển đổi giữa các phân hệ Admin & Giảng viên, KHÔNG nhảy sang học viên */}
        <nav className={styles.nav}>
          <button
            type="button"
            className={activeTab === 'overview' ? styles.activeNav : ''}
            onClick={() => setActiveTab('overview')}
          >
            Dashboard
          </button>

          <button
            type="button"
            className={activeTab !== 'overview' ? styles.activeNav : ''}
            onClick={() => setActiveTab('users')}
          >
            Admin Workspace
          </button>

        </nav>

        {/* Góc phải Profile */}
        <div className={styles.profile}>
          <NotificationBell />
          <span className={styles.avatar}>{avatarText}</span>
          <span className={styles.profileName}>{adminName}</span>
          <button
            type="button"
            className={styles.signOut}
            onClick={handleSignOut}
          >
            Sign out
          </button>
        </div>
      </header>

      {/* 2. NỘI DUNG CHÍNH THEO TỪNG TAB TRONG FIGMA */}
      <main className={styles.main}>
        <div className={styles.pageIntro}>
          <p className={styles.eyebrow}>ADMIN · REPORTING & AUDIT</p>
          <div className={styles.titleRow}>
            <div>
              <h1 className={styles.pageTitle}>
                {activeTab === 'overview' && 'Admin Dashboard'}
                {activeTab === 'users' && 'User Management'}
                {activeTab === 'reports' && 'Content Reports'}
                {activeTab === 'audit' && 'Audit Log'}
              </h1>
              <p className={styles.pageDesc}>
                {activeTab === 'overview' && 'Platform overview and operational activity.'}
                {activeTab === 'users' && 'Manage platform accounts, roles, and account access.'}
                {activeTab === 'reports' && 'Review reported violations and keep learning spaces safe.'}
                {activeTab === 'audit' && "Review the platform's account and course activity history."}
              </p>
            </div>

            {activeTab === 'users' && (
              <button type="button" className={styles.btnPrimary}>
                + Invite User
              </button>
            )}
          </div>

          {/* Hàng Sub-tabs ngang chuẩn Figma */}
          <nav className={styles.subTabs}>
            <button
              type="button"
              className={`${styles.subTabBtn} ${activeTab === 'overview' ? styles.subTabBtnActive : ''}`}
              onClick={() => setActiveTab('overview')}
            >
              Overview
            </button>
            <button
              type="button"
              className={`${styles.subTabBtn} ${activeTab === 'users' ? styles.subTabBtnActive : ''}`}
              onClick={() => setActiveTab('users')}
            >
              Users
            </button>
            <button
              type="button"
              className={`${styles.subTabBtn} ${activeTab === 'reports' ? styles.subTabBtnActive : ''}`}
              onClick={() => setActiveTab('reports')}
            >
              Content Reports (#62)
            </button>
            <button
              type="button"
              className={`${styles.subTabBtn} ${activeTab === 'audit' ? styles.subTabBtnActive : ''}`}
              onClick={() => setActiveTab('audit')}
            >
              Audit Log (#62)
            </button>
          </nav>
        </div>

        {/* 3. NỘI DUNG TỪNG TAB */}
        {activeTab === 'overview' && (
          <div>
            {/* 3 Thẻ thống kê chuẩn Figma */}
            <div className={styles.statsOverviewGrid}>
              <div className={styles.statOverviewCard}>
                <span className={styles.statOverviewLabel}>Total users</span>
                <span className={styles.statOverviewNumber}>1,248</span>
                <span className={styles.statOverviewHint}>1,180 students · 62 instructors · 6 admins</span>
              </div>
              <div className={styles.statOverviewCard}>
                <span className={styles.statOverviewLabel}>Platform courses</span>
                <span className={styles.statOverviewNumber}>86</span>
                <span className={styles.statOverviewHint}>64 published · 22 draft</span>
              </div>
              <div className={styles.statOverviewCard}>
                <span className={styles.statOverviewLabel}>Pending reviews</span>
                <span className={styles.statOverviewNumber}>12</span>
                <span className={styles.statOverviewHint}>Course submissions awaiting approval</span>
              </div>
            </div>

            {/* Bảng Recent Activity */}
            <div className={styles.tableCard} style={{ marginTop: 24 }}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>Activity</th>
                    <th>User / Course</th>
                    <th>Time</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>New instructor account created</td>
                    <td>Omar Hassan</td>
                    <td>Today · 09:10</td>
                  </tr>
                  <tr>
                    <td>Course submitted for review</td>
                    <td>Python for Beginners</td>
                    <td>Today · 08:45</td>
                  </tr>
                  <tr>
                    <td>Course published</td>
                    <td>Introduction to UX Design</td>
                    <td>Oct 6 · 16:20</td>
                  </tr>
                  <tr>
                    <td>User account suspended</td>
                    <td>Michael Brown</td>
                    <td>Oct 6 · 14:05</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        )}

        {activeTab === 'users' && <UserManagement />}
        {activeTab === 'reports' && <ContentReports />}
        {activeTab === 'audit' && <AuditLogs />}
      </main>

      <footer className={styles.footer}>
        <span>CO3103 · Group 6 · Admin Workspace</span>
        <span>Help & documentation</span>
      </footer>
    </div>
  );
}

export default AdminWorkspace;