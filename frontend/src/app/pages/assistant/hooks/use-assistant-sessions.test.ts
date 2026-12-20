// Xóa cuộc trò chuyện thì bỏ luôn thẻ đọc file (và file) của cuộc đó khỏi bộ nhớ (kho thẻ giữ tới khi tải lại trang)
import { act, renderHook, waitFor } from '@testing-library/react'
import { importCardStore, resetImportCards } from './import-card-store'
import type { ImportCard } from './use-assistant-import'
import { useAssistantSessions } from './use-assistant-sessions'

const svc = vi.hoisted(() => ({ listSessions: vi.fn(), deleteSession: vi.fn() }))
vi.mock('@/shared/services/ai.service', () => ({ default: svc }))

const card = (key: string): ImportCard => ({
  key,
  fileName: 'bang-gia.jpg',
  time: '09:00',
  afterQuestions: 0,
  file: new File(['x'], 'bang-gia.jpg'),
  status: 'done'
})

beforeEach(() => {
  vi.clearAllMocks()
  resetImportCards()
  svc.listSessions.mockResolvedValue({ data: { items: [], page: 1, size: 20 } })
})

it('xóa cuộc trò chuyện thì bỏ thẻ đọc file của cuộc đó, thẻ của cuộc khác giữ nguyên', async () => {
  svc.deleteSession.mockResolvedValue({ data: undefined })
  importCardStore.add(7, 's1', card('a'))
  importCardStore.add(7, 's2', card('b'))
  const { result } = renderHook(() => useAssistantSessions(vi.fn()))
  await waitFor(() => expect(svc.listSessions).toHaveBeenCalled())

  await act(async () => {
    expect(await result.current.remove('s1')).toBeNull()
  })
  expect(importCardStore.get(7, 's1')).toEqual([])
  expect(importCardStore.get(7, 's2').map((item) => item.key)).toEqual(['b'])
})

it('xóa không được (lỗi máy chủ) thì thẻ vẫn còn', async () => {
  svc.deleteSession.mockRejectedValue(new Error('500'))
  importCardStore.add(7, 's1', card('a'))
  const { result } = renderHook(() => useAssistantSessions(vi.fn()))
  await waitFor(() => expect(svc.listSessions).toHaveBeenCalled())

  await act(async () => {
    expect(await result.current.remove('s1')).not.toBeNull()
  })
  expect(importCardStore.get(7, 's1').map((item) => item.key)).toEqual(['a'])
})
