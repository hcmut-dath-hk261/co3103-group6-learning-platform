import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { NewAssignmentForm } from '../NewAssignmentForm';
import { courseService } from '../../../services/courseService';

const chapters = [{ id: 7, course_id: 3, title: 'Chapter 1', position: 1, lessons: [] }];

describe('NewAssignmentForm', () => {
  it('asks for a title before calling the API', async () => {
    const create = vi.spyOn(courseService, 'createAssignment');
    render(<NewAssignmentForm courseId={3} chapters={chapters as never} onCreated={vi.fn()} onCancel={vi.fn()} />);
    fireEvent.click(screen.getByRole('button', { name: 'Create assignment' }));
    expect(await screen.findByText('Give the assignment a title.')).toBeInTheDocument();
    expect(create).not.toHaveBeenCalled();
  });

  it('creates a published assignment on the chosen chapter', async () => {
    const created = { id: 41, course_id: 3, chapter_id: 7, kind: 'assignment', title: 'Build an API' };
    const create = vi.spyOn(courseService, 'createAssignment').mockResolvedValue(created as never);
    const onCreated = vi.fn();
    render(<NewAssignmentForm courseId={3} chapters={chapters as never} onCreated={onCreated} onCancel={vi.fn()} />);

    fireEvent.change(screen.getByLabelText(/Title/), { target: { value: '  Build an API ' } });
    fireEvent.change(screen.getByLabelText(/Chapter/), { target: { value: '7' } });
    fireEvent.change(screen.getByLabelText(/Attempts allowed/), { target: { value: '2' } });
    fireEvent.click(screen.getByRole('button', { name: 'Create assignment' }));

    await waitFor(() => expect(onCreated).toHaveBeenCalledWith(created));
    expect(create).toHaveBeenCalledWith(3, {
      title: 'Build an API', instructions: '', chapter_id: 7, due_at: null, max_attempts: 2, is_published: true,
    });
  });
});
