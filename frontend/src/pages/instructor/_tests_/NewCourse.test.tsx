import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { NewCourse } from '../NewCourse';
import { courseService } from '../../../services/courseService';

describe('NewCourse Form Component', () => {
  it('hiển thị đầy đủ các trường nhập liệu từ Figma', async () => {
    render(<NewCourse onCancel={vi.fn()} onCourseCreated={vi.fn()} />);

    expect(screen.getByLabelText(/Course title/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Subtitle/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Description/i)).toBeInTheDocument();
    expect(screen.getByText(/Difficulty level/i)).toBeInTheDocument();
  });

  it('báo lỗi khi để trống Course title và bấm Save Draft', async () => {
    render(<NewCourse onCancel={vi.fn()} onCourseCreated={vi.fn()} />);

    const saveBtn = screen.getByRole('button', { name: /Save course draft/i });
    fireEvent.click(saveBtn);

    expect(await screen.findByText(/Please enter a course title/i)).toBeInTheDocument();
  });

  it('gọi hàm tạo khóa học thành công khi điền thông tin hợp lệ', async () => {
    const handleCreated = vi.fn();
    vi.spyOn(courseService, 'createCourse').mockResolvedValue({
      id: 999,
      slug: 'ux-design-basics',
      title: 'UX Design Basics',
      summary: 'A short subtitle',
      level: 'beginner',
      status: 'draft',
      instructor_id: 101,
      instructor_name: 'Instructor',
      published_at: null,
      created_at: '',
      updated_at: '',
      topics: [],
      chapters: []
    });

    render(<NewCourse onCancel={vi.fn()} onCourseCreated={handleCreated} />);

    fireEvent.change(screen.getByLabelText(/Course title/i), {
      target: { value: 'UX Design Basics' }
    });

    const saveBtn = screen.getByRole('button', { name: /Save course draft/i });
    fireEvent.click(saveBtn);

    await waitFor(() => {
      expect(handleCreated).toHaveBeenCalledWith(999);
    });
  });
});