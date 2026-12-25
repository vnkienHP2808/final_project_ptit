import { act, renderHook, waitFor } from '@testing-library/react'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import aiService from '@/shared/services/ai.service'
import { useChatFiles } from './use-chat-files'

vi.mock('@/shared/services/ai.service', () => ({
  default: { uploadChatFile: vi.fn(), deleteChatFile: vi.fn() }
}))
const svc = vi.mocked(aiService)
const file = (name: string) => new File(['x'], name)
const saved = (id: string, name: string) => ({
  data: { id, name, kind: 'text' as const, pages: 2, chars: 1, created_at: '' }
})
const aiError = (status: number, data: unknown) => {
  const config = { headers: new AxiosHeaders(), url: '/ai/chat/s1/files' }
  const response = { status, data, headers: {}, config, statusText: '' } as AxiosResponse
  return new AxiosError('Request failed', 'ERR_BAD_RESPONSE', config, null, response)
}

describe('useChatFiles', () => {
  beforeEach(() => vi.resetAllMocks())

  it('chip đang đọc rồi sẵn sàng, giữ file gốc để nhập sản phẩm', async () => {
    svc.uploadChatFile.mockResolvedValue(saved('f1', 'hoa-don.pdf') as never)
    const { result } = renderHook(() => useChatFiles('s1'))
    act(() => void result.current.attach(file('hoa-don.pdf')))
    expect(result.current.chips[0].status).toBe('reading')
    expect(result.current.reading).toBe(true)
    await waitFor(() => expect(result.current.readyIds).toEqual(['f1']))
    expect(result.current.chips[0].file?.name).toBe('hoa-don.pdf')
    expect(svc.uploadChatFile).toHaveBeenCalledWith('s1', expect.any(File))
  })

  it('lỗi của AI hiện trên chip, chip lỗi không tính vào giới hạn', async () => {
    svc.uploadChatFile.mockRejectedValue(aiError(422, { code: 'unsupported_file', detail: 'Chưa đọc được file .doc.' }))
    const { result } = renderHook(() => useChatFiles('s1'))
    await act(() => result.current.attach(file('a.doc')))
    expect(result.current.chips[0]).toMatchObject({ status: 'error', error: 'Chưa đọc được file .doc.' })
    expect(result.current.full).toBe(false)
  })

  it('đọc quá lâu thì chip nói về file, không nói về câu hỏi', async () => {
    svc.uploadChatFile.mockRejectedValue(new AxiosError('timeout', 'ECONNABORTED', { headers: new AxiosHeaders() }))
    const { result } = renderHook(() => useChatFiles('s1'))
    await act(() => result.current.attach(file('scan.pdf')))
    expect(result.current.chips[0].error).toMatch(/đọc file/i)
  })

  it('đủ 3 file thì full; gỡ chip gọi xóa trên AI', async () => {
    const { result } = renderHook(() => useChatFiles('s1'))
    act(() => result.current.restore([1, 2, 3].map((i) => saved(`f${i}`, `t${i}.pdf`).data)))
    expect(result.current.full).toBe(true)
    svc.deleteChatFile.mockResolvedValue({} as never)
    await act(() => result.current.remove('f2'))
    expect(svc.deleteChatFile).toHaveBeenCalledWith('s1', 'f2')
    expect(result.current.readyIds).toEqual(['f1', 'f3'])
  })

  it('gỡ chip lỗi không gọi AI', async () => {
    svc.uploadChatFile.mockRejectedValue(aiError(422, { code: 'attachment_empty', detail: 'Không đọc được chữ nào.' }))
    const { result } = renderHook(() => useChatFiles('s1'))
    await act(() => result.current.attach(file('trang.txt')))
    await act(() => result.current.remove(result.current.chips[0].key))
    expect(result.current.chips).toEqual([])
    expect(svc.deleteChatFile).not.toHaveBeenCalled()
  })

  it('đổi cuộc trò chuyện thì bỏ hết chip', () => {
    const { result, rerender } = renderHook(({ sid }) => useChatFiles(sid), { initialProps: { sid: 's1' } })
    act(() => result.current.restore([saved('f1', 'a.pdf').data]))
    rerender({ sid: 's2' })
    expect(result.current.chips).toEqual([])
  })
})
