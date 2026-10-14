export type Goal = {
  id: number
  slug: string
  name: string
  description: string
}

// IDs follow the requested 0–5 mapping for the supplied goal list.
export const goals: Goal[] = [
  { id: 0, slug: 'python-basics', name: 'Learn Python from scratch', description: 'Start with variables, types, loops and functions.' },
  { id: 1, slug: 'python-intermediate', name: 'Write real Python programs', description: 'Work with files, exceptions, modules and testing.' },
  { id: 2, slug: 'sql-fundamentals', name: 'Query data with SQL', description: 'Write queries, combine tables and aggregate data.' },
  { id: 3, slug: 'sql-design', name: 'Design and tune a database', description: 'Learn schema design, indexes and transactions.' },
  { id: 4, slug: 'web-fastapi', name: 'Build APIs with FastAPI', description: 'Create and test APIs with Python and FastAPI.' },
  { id: 5, slug: 'web-flask-django', name: 'Build web apps with Flask or Django', description: 'Build web applications with popular Python frameworks.' },
]
