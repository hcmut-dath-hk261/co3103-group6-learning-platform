export interface QuizOption {
  id?: number;
  text: string;
  is_correct: boolean;
}

export interface QuizQuestion {
  id: number;
  quiz_id: number;
  position: number;
  kind: 'single_choice' | 'multiple_choice';
  prompt: string;
  topic_id: number;
  options: QuizOption[];
}

export interface QuizOut {
  id: number;
  course_id: number;
  title: string;
  instructions: string;
  questions: QuizQuestion[];
  is_published: boolean;
}