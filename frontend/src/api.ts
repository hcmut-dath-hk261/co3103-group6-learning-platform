export type Health = { status: string; database: string }

// Dev server và nginx đều chuyển /api sang backend, nên chỉ cần đường dẫn tương đối.
export async function fetchHealth(): Promise<Health> {
  const response = await fetch('/api/health')
  return (await response.json()) as Health
}
