import { describe, expect, it, vi } from 'vitest'
vi.mock('element-plus', () => ({ ElMessage: { error: vi.fn() } }))
import { parseSSE, money, percent } from '../src/api'

describe('stream framing and metric display', () => {
  it('retains incomplete events across network chunks', () => {
    const first = parseSSE('data: {"type":"delta","content":"用户"}\n\ndata: {"type":"del')
    expect(first.events[0].content).toBe('用户')
    const second = parseSSE(first.rest + 'ta","content":"画像"}\n\ndata: {"type":"done"}\n\n')
    expect(second.events.map(e => e.type)).toEqual(['delta', 'done'])
    expect(second.events[0].content).toBe('画像')
    expect(second.rest).toBe('')
  })
  it('handles CRLF and ignores comments and done sentinel', () => {
    expect(parseSSE(': heartbeat\r\n\r\ndata: {"type":"done"}\r\n\r\ndata: [DONE]\r\n\r\n').events).toEqual([{ type: 'done' }])
  })
  it('distinguishes missing from zero metrics', () => {
    expect(percent(null)).toBe('—')
    expect(percent(0)).toBe('0.0%')
    expect(money(undefined)).toBe('—')
    expect(money(1200.5)).toBe('1,200.5')
  })
})
