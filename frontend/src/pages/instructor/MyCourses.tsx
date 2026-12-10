import React, { useState, useEffect } from 'react';
import type { CourseOut } from '../../types/course';
import { courseService } from '../../services/courseService';
import { errorMessage } from '../../api';
import styles from './InstructorWorkspace.module.css';

interface MyCoursesProps {
  onCreateCourse: () => void;
  onEditCourse: (courseId: number) => void;
}

export const MyCourses: React.FC<MyCoursesProps> = ({ onCreateCourse, onEditCourse }) => {
  const [courses, setCourses] = useState<CourseOut[]>([]);
  const [activeTab, setActiveTab] = useState<'all' | 'published' | 'draft'>('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    courseService.getMyCourses()
      .then((res: any) => {
        const list = Array.isArray(res)
          ? res
          : Array.isArray(res?.courses)
          ? res.courses
          : Array.isArray(res?.items)
          ? res.items
          : Array.isArray(res?.data)
          ? res.data
          : [];
        setCourses(list);
      })
      .catch((cause) => setError(errorMessage(cause, 'Could not load your courses.')));
  }, []);

  const courseList = Array.isArray(courses) ? courses : [];

  const publishedCount = courseList.filter(c => c.status === 'published').length;
  const draftCount = courseList.filter(c => c.status === 'draft').length;

  const filteredCourses = courseList.filter(course => {
    const matchesTab =
      activeTab === 'all' ||
      (activeTab === 'published' && course.status === 'published') ||
      (activeTab === 'draft' && course.status === 'draft');
    const matchesSearch = (course.title || '').toLowerCase().includes(searchTerm.toLowerCase());
    return matchesTab && matchesSearch;
  });

  return (
    <div className={styles.container}>
      {/* Top Header */}
      <div className={styles.headerRow}>
        <div>
          <span className={styles.eyebrow}>INSTRUCTOR</span>
          <h1 className={styles.title}>My Courses</h1>
          <p className={styles.subtitle}>Create, organize, and publish your learning content.</p>
        </div>
        <button
          type="button"
          onClick={onCreateCourse}
          className={styles.btnPrimary}
          aria-label="Create new course"
        >
          + Create New Course
        </button>
      </div>

      {/* Tabs & Search Bar */}
      <div className={styles.filterRow}>
        <div className={styles.tabGroup}>
          <button
            type="button"
            onClick={() => setActiveTab('all')}
            className={`${styles.tabBtn} ${activeTab === 'all' ? styles.tabBtnActive : ''}`}
          >
            All courses ({courseList.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('published')}
            className={`${styles.tabBtn} ${activeTab === 'published' ? styles.tabBtnActive : ''}`}
          >
            Published ({publishedCount})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('draft')}
            className={`${styles.tabBtn} ${activeTab === 'draft' ? styles.tabBtnActive : ''}`}
          >
            Draft ({draftCount})
          </button>
        </div>

        <div>
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search my courses"
            className={styles.searchInput}
            aria-label="Search my courses"
          />
        </div>
      </div>

      {error && (
        <div className={styles.alertError} role="alert">
          {error}
        </div>
      )}

      {/* Course Cards Grid */}
      {filteredCourses.length === 0 ? (
        <div className={styles.emptyState}>
          <p>No courses found matching your criteria.</p>
        </div>
      ) : (
        <div className={styles.courseGrid}>
          {filteredCourses.map((c) => (
            <div key={c.id} className={styles.courseCard}>
              <div>
                <div className={styles.courseCover}>
                  <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" style={{ color: 'var(--ink-ghost)' }} strokeWidth="1.5">
                    <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
                    <circle cx="8.5" cy="8.5" r="1.5"/>
                    <polyline points="21 15 16 10 5 21"/>
                  </svg>
                  <span style={{ marginTop: '8px' }}>Course cover image</span>
                </div>
                <div className={styles.courseBody}>
                  <h3 className={styles.courseTitle}>{c.title}</h3>
                  <div className={styles.courseMeta}>
                    <span className={c.status === 'published' ? styles.badgePublished : styles.badgeDraft}>
                      {c.status === 'published' ? 'Published' : 'Draft'}
                    </span>
                    <span>0 students</span>
                  </div>
                </div>
              </div>

              <div className={styles.cardFooter}>
                <span style={{ fontSize: '0.75rem', color: 'var(--ink-faint)' }}>Course id: #{c.id}</span>
                <button
                  type="button"
                  onClick={() => onEditCourse(c.id)}
                  className={styles.btnOutline}
                  aria-label={`Edit course ${c.title}`}
                >
                  Edit Course
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Footer Info */}
      <div className={styles.footerText}>
        {courseList.length} courses · Last updated {new Date().toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })}
      </div>
    </div>
  );
};