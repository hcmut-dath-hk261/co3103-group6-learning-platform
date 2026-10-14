import React from 'react';
import styles from './DashboardLayout.module.css';

export const DashboardLayout = ({ 
  children, 
  activeTab = 'courses', 
  userName = 'Maya Chen', 
  notificationCount = 3 
}: { 
  children?: any; 
  activeTab?: string; 
  userName?: string; 
  notificationCount?: number; 
}) => {
  return (
    <div className={styles.dashboardContainer}>
      {/* THANH ĐIỀU HƯỚNG NGANG (HORIZONTAL NAVBAR) */}
      <header className={styles.navbar}>
        <div className={styles.navLeft}>
          <div className={styles.logo}>LearnHub</div>
          <span className={styles.workspaceBadge}>Instructor workspace</span>
          
          <nav className={styles.navLinks}>
            <a href="#dashboard" className={`${styles.navItem} ${activeTab === 'dashboard' ? styles.active : ''}`}>
              Dashboard
            </a>
            <a href="#courses" className={`${styles.navItem} ${activeTab === 'courses' ? styles.active : ''}`}>
              Courses
            </a>
            <a href="#grading" className={`${styles.navItem} ${activeTab === 'grading' ? styles.active : ''}`}>
              Grading
            </a>
            <a href="#admin" className={`${styles.navItem} ${activeTab === 'admin' ? styles.active : ''}`}>
              Admin
            </a>
          </nav>
        </div>

        <div className={styles.navRight}>
          <div className={styles.notification}>
            <span>Notification</span>
            {notificationCount > 0 && <span className={styles.badge}>{notificationCount}</span>}
          </div>
          <div className={styles.userProfile}>
            <div className={styles.avatarPlaceholder}>MC</div>
            <span className={styles.userName}>{userName}</span>
          </div>
        </div>
      </header>

      {/* NỘI DUNG CHÍNH BÊN DƯỚI */}
      <main className={styles.mainContent}>
        {children}
      </main>

      {/* FOOTER */}
      <footer className={styles.footer}>
        <span>Help & documentation</span>
        <span>LearnHub - Online learning</span>
      </footer>
    </div>
  );
};

export default DashboardLayout;