// The list endpoints return one page at a time: ?page= (from 1) and ?size= (default 10, at most 100)
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}

export function pageQuery(page?: string, size?: string) {
  const p = Math.max(1, parseInt(page ?? '', 10) || 1);
  const s = Math.min(100, Math.max(1, parseInt(size ?? '', 10) || 10));
  return { page: p, size: s, skip: (p - 1) * s, take: s };
}
