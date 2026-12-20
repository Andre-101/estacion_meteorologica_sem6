const BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
export async function get(path, params = {}, signal) {
  const query = new URLSearchParams(Object.entries(params).filter(([, value]) => value !== '' && value != null))
  const response = await fetch(BASE + '/api' + path + (query.size ? '?' + query : ''), { signal })
  if (!response.ok) throw new Error(`Error HTTP ${response.status}`)
  return response.json()
}
export async function historySeries(filters, signal) {
  const first = await get('/lecturas', { ...filters, orden: 'asc', page: 1, page_size: 500 }, signal)
  const values = [...first.items]
  for (let page = 2; page <= Math.ceil(first.total / 500); page++) {
    const next = await get('/lecturas', { ...filters, orden: 'asc', page, page_size: 500 }, signal)
    values.push(...next.items)
  }
  return values
}
