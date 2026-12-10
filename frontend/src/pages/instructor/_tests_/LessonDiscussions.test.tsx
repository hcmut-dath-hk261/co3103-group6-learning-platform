import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { LessonDiscussions } from '../LessonDiscussions';
import { courseService } from '../../../services/courseService';
import * as interaction from '../../../services/interactionService';
import type { CourseDetailOut, CourseOut } from '../../../types/course';

const now = new Date().toISOString();
const course: CourseOut = {
  id: 7, slug: 'sql-basics', title: 'SQL Basics', summary: '', level: 'beginner', status: 'published',
  instructor_id: 3, instructor_name: 'Instructor', published_at: now, created_at: now, updated_at: now, topics: [],
};
const detail: CourseDetailOut = {
  ...course,
  chapters: [{
    id: 1, course_id: 7, position: 1, title: 'Queries',
    lessons: [
      { id: 71, chapter_id: 1, position: 1, title: 'SELECT', summary: '', material_kinds: ['text'] },
      { id: 72, chapter_id: 1, position: 2, title: 'WHERE', summary: '', material_kinds: ['text'] },
    ],
  }],
};
const thread: interaction.Thread = {
  id: 501, lesson_id: 71, author_id: 9, author_name: 'Learner One', title: 'Why is my query empty?',
  body: 'I get no rows.', is_hidden: false, created_at: now, updated_at: now,
};

beforeEach(() => {
  vi.spyOn(courseService, 'getMyCourses').mockResolvedValue([{ ...course, learner_count: 0 }]);
  vi.spyOn(courseService, 'getCourseDetail').mockResolvedValue(detail);
  vi.spyOn(interaction, 'fetchThreadPosts').mockResolvedValue({ items: [], total: 0, page: 1, page_size: 10 });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

test('an instructor reads learner questions on a lesson and replies', async () => {
  const threads = vi.spyOn(interaction, 'fetchLessonThreads').mockResolvedValue({ items: [thread], total: 1, page: 1, page_size: 10 });
  const reply = vi.spyOn(interaction, 'createThreadPost').mockResolvedValue({
    id: 900, thread_id: 501, author_id: 3, author_name: 'Instructor', body: 'Check the WHERE clause.',
    is_hidden: false, created_at: now, updated_at: now,
  });

  render(<LessonDiscussions />);

  fireEvent.click(await screen.findByRole('button', { name: /Why is my query empty\?/ }));
  expect(threads).toHaveBeenCalledWith(71);
  expect(screen.queryByRole('button', { name: 'Ask a question' })).not.toBeInTheDocument();

  fireEvent.change(await screen.findByLabelText('Your reply'), { target: { value: 'Check the WHERE clause.' } });
  fireEvent.click(screen.getByRole('button', { name: 'Post reply' }));

  await waitFor(() => expect(reply).toHaveBeenCalledWith(501, 'Check the WHERE clause.'));
  expect(await screen.findByText('Check the WHERE clause.')).toBeInTheDocument();
});

test('choosing another lesson loads its questions', async () => {
  const threads = vi.spyOn(interaction, 'fetchLessonThreads').mockResolvedValue({ items: [], total: 0, page: 1, page_size: 10 });

  render(<LessonDiscussions />);

  expect(await screen.findByText('No learner questions on this lesson yet.')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Lesson'), { target: { value: '72' } });

  await waitFor(() => expect(threads).toHaveBeenCalledWith(72));
});

test('an instructor without courses sees an empty state', async () => {
  vi.mocked(courseService.getMyCourses).mockResolvedValue([]);

  render(<LessonDiscussions />);

  expect(await screen.findByText('You have no courses yet.')).toBeInTheDocument();
});
