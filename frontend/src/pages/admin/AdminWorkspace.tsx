import { useState } from 'react';
import { useRouter } from '../../router';
import { useAuth } from '../../auth';
import { NotificationBell } from '../../components/NotificationBell';
import { UserManagement } from './UserManagement';
import { CourseReport } from '../instructor/CourseReport';
import { ContentReports } from './ContentReports';
import { AuditLogs } from './AuditLogs';
import styles from './AdminWorkspace.module.css';

export function AdminWorkspace() {
  const { navigate } = useRouter();
  const { user, signOut } = useAuth();

  const [activeTab, setActiveTab] = useState<
    'overview' | 'users' | 'course-reports' | 'reports' | 'audit'
  >('overview');

  const adminName = user?.full_name || 'Admin';
  const avatarText =
    adminName
      .split(' ')
      .map((w) => w[0])
      .join('')
      .substring(0, 2)
      .toUpperCase() || 'AD';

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
      <header className={styles.header}>
        <button
          type="button"
          className={styles.brand}
          onClick={() => setActiveTab('overview')}
          style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
        >
          <span className={styles.brandMark}>C</span>
          <span>CO3103 · Group 6</span>
        </button>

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

      <main className={styles.main}>
        <div className={styles.pageIntro}>
          <p className={styles.eyebrow}>ADMIN · REPORTING & AUDIT</p>
          <div className={styles.titleRow}>
            <div>
              <h1 className={styles.pageTitle}>
                {activeTab === 'overview' && 'Admin Dashboard'}
                {activeTab === 'users' && 'User Management'}
                {activeTab === 'course-reports' && 'Course Reports'}
                {activeTab === 'reports' && 'Content Reports'}
                {activeTab === 'audit' && 'Audit Log'}
              </h1>
              <p className={styles.pageDesc}>
                {activeTab === 'overview' && 'Platform overview and operational activity.'}
                {activeTab === 'users' && 'Manage platform accounts, roles, and account access.'}
                {activeTab === 'course-reports' && 'Monitor course enrollments, completions, and average scores.'}
                {activeTab === 'reports' && 'Review reported violations and keep learning spaces safe.'}
                {activeTab === 'audit' && "Review the platform's account and course activity history."}
              </p>
            </div>
          </div>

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
              className={`${styles.subTabBtn} ${activeTab === 'course-reports' ? styles.subTabBtnActive : ''}`}
              onClick={() => setActiveTab('course-reports')}
            >
              Course Reports
            </button>
            <button
              type="button"
              className={`${styles.subTabBtn} ${activeTab === 'reports' ? styles.subTabBtnActive : ''}`}
              onClick={() => setActiveTab('reports')}
            >
              Content Reports
            </button>
            <button
              type="button"
              className={`${styles.subTabBtn} ${activeTab === 'audit' ? styles.subTabBtnActive : ''}`}
              onClick={() => setActiveTab('audit')}
            >
              Audit Log
            </button>
          </nav>
        </div>

        {activeTab === 'overview' && (
          <div>
            <div className={styles.statsOverviewGrid}>
              <div className={styles.statOverviewCard}>
                <span className={styles.statOverviewLabel}>Total users</span>
                <span className={styles.statOverviewNumber}>1,248</span>
                <span className={styles.statOverviewHint}>1,180 learners · 62 instructors · 6 admins</span>
              </div>
              <div className={styles.statOverviewCard}>
                <span className={styles.statOverviewLabel}>Platform courses</span>
                <span className={styles.statOverviewNumber}>86</span>
                <span className={styles.statOverviewHint}>64 published · 22 draft</span>
              </div>
              <div className={styles.statOverviewCard}>
                <span className={styles.statOverviewLabel}>Pending reviews</span>
                <span className={styles.statOverviewNumber}>12</span>
                <span className={styles.statOverviewHint}>Content reports awaiting review</span>
              </div>
            </div>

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
        {activeTab === 'course-reports' && <CourseReport />}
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