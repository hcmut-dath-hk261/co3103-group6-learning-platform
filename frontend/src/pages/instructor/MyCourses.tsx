import { useState, useEffect } from 'react';
import { Button } from '../../components';
import type { CourseOut } from '../../types/course';
import { courseService } from '../../services/courseService';

interface MyCoursesProps {
  onCreateCourse: () => void;
  onEditCourse: (courseId: number) => void;
}

export const MyCourses: React.FC<MyCoursesProps> = ({ onCreateCourse, onEditCourse }) => {
  const [courses, setCourses] = useState<CourseOut[]>([]);
  const [activeTab, setActiveTab] = useState<'all' | 'published' | 'draft'>('all');
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    courseService.getMyCourses().then(setCourses);
  }, []);

  const publishedCount = courses.filter(c => c.status === 'published').length;
  const draftCount = courses.filter(c => c.status === 'draft').length;

  const filteredCourses = courses.filter(course => {
    const matchesTab =
      activeTab === 'all' ||
      (activeTab === 'published' && course.status === 'published') ||
      (activeTab === 'draft' && course.status === 'draft');
    const matchesSearch = course.title.toLowerCase().includes(searchTerm.toLowerCase());
    return matchesTab && matchesSearch;
  });

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-6">
      {/* Top Header */}
      <div className="flex justify-between items-start">
        <div>
          <span className="text-xs uppercase tracking-wider text-gray-500 font-semibold">INSTRUCTOR</span>
          <h1 className="text-2xl font-bold text-gray-900 mt-1">My Courses</h1>
          <p className="text-sm text-gray-500 mt-0.5">Create, organize, and publish your learning content.</p>
        </div>
        <Button
          type="button"
          onClick={onCreateCourse}
          ariaLabel="Tạo khóa học mới"
        >
          + Create New Course
        </Button>
      </div>

      {/* Tabs & Search Bar */}
      <div className="flex flex-col sm:flex-row justify-between items-center gap-4 border-b border-gray-200 pb-2">
        <div className="flex space-x-6 text-sm font-medium">
          <button
            onClick={() => setActiveTab('all')}
            className={`pb-2 ${activeTab === 'all' ? 'border-b-2 border-gray-900 text-gray-900 font-semibold' : 'text-gray-500 hover:text-gray-700'}`}
          >
            All courses ({courses.length})
          </button>
          <button
            onClick={() => setActiveTab('published')}
            className={`pb-2 ${activeTab === 'published' ? 'border-b-2 border-gray-900 text-gray-900 font-semibold' : 'text-gray-500 hover:text-gray-700'}`}
          >
            Published ({publishedCount})
          </button>
          <button
            onClick={() => setActiveTab('draft')}
            className={`pb-2 ${activeTab === 'draft' ? 'border-b-2 border-gray-900 text-gray-900 font-semibold' : 'text-gray-500 hover:text-gray-700'}`}
          >
            Draft ({draftCount})
          </button>
        </div>

        <div className="w-full sm:w-72">
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="🔍 Search my courses"
            className="w-full border border-gray-300 rounded px-3 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-gray-800"
            aria-label="Search my courses"
          />
        </div>
      </div>

      {/* Course Cards Grid */}
      {filteredCourses.length === 0 ? (
        <div className="text-center py-16 bg-gray-50 border border-dashed rounded-lg">
          <p className="text-gray-500 text-sm">No courses found matching your criteria.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredCourses.map((c) => (
            <div key={c.id} className="border border-gray-200 rounded-lg overflow-hidden bg-white shadow-sm flex flex-col justify-between">
              <div>
                {/* Cover Placeholder */}
                <div className="h-40 bg-gray-100 border-b flex flex-col items-center justify-center text-gray-400">
                  <span className="text-2xl">🖼️</span>
                  <span className="text-xs mt-1">Course cover image</span>
                </div>
                <div className="p-4 space-y-2">
                  <h3 className="font-semibold text-gray-900 text-base line-clamp-1">{c.title}</h3>
                  <div className="flex items-center gap-2">
                    <span className={`text-xs px-2 py-0.5 rounded font-medium ${c.status === 'published' ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-700'}`}>
                      {c.status === 'published' ? 'Published' : 'Draft'}
                    </span>
                    <span className="text-xs text-gray-500">0 students</span>
                  </div>
                </div>
              </div>

              <div className="p-4 pt-0 flex justify-between items-center border-t border-gray-50 mt-2">
                <span className="text-xs text-gray-500">Course id: #{c.id}</span>
                <Button
                  type="button"
                  onClick={() => onEditCourse(c.id)}
                  ariaLabel={`Edit course ${c.title}`}
                >
                  Edit Course
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Footer Info */}
      <div className="pt-4 text-xs text-gray-400 border-t">
        {courses.length} courses · Last updated {new Date().toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })}
      </div>
    </div>
  );
};