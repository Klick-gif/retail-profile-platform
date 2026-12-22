import { ElMessage } from 'element-plus'

export type Row = Record<string, any>

export async function api<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  try {
    const response = await fetch('/api' + path, { ...options, headers })
    if (!response.ok) {
      const body = await response.json().catch(() => ({}))
      const detail = Array.isArray(body.detail) ? body.detail.map((x: Row) => x.msg).join('；') : body.detail
      throw new Error(detail || `请求失败（${response.status}）`)
    }
    return response.json()
  } catch (error) {
    if (error instanceof Error && error.name !== 'AbortError') ElMessage.error(error.message)
    throw error
  }
}

export const post = <T = any>(path: string, body: unknown = {}) => api<T>(path, { method: 'POST', body: JSON.stringify(body) })
export const put = <T = any>(path: string, body: unknown) => api<T>(path, { method: 'PUT', body: JSON.stringify(body) })
export const money = (v: number | null | undefined) => v == null ? '—' : new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 }).format(v)
export const integer = (v: number | null | undefined) => v == null ? '—' : new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 0 }).format(v)
export const percent = (v: number | null | undefined) => v == null ? '—' : (v * 100).toFixed(1) + '%'
export const downloadReport = (format: string, params: Record<string, string> = {}) => window.open('/api/reports/export?' + new URLSearchParams({ format, ...params }), '_blank')

export function parseSSE(buffer: string): { events: Row[]; rest: string } {
  const normalized = buffer.replace(/\r\n/g, '\n')
  const blocks = normalized.split('\n\n')
  const rest = blocks.pop() || ''
  const events: Row[] = []
  for (const block of blocks) {
    const data = block.split('\n').filter(line => line.startsWith('data:')).map(line => line.slice(5).trimStart()).join('\n')
    if (data && data !== '[DONE]') events.push(JSON.parse(data))
  }
  return { events, rest }
}
