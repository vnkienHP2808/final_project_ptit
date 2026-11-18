import { useState } from 'react'
import { Button, Dialog, IconButton, Input, Switch, useConfirm, useToast } from '@/shared/design-system'
import type { MemoryItem } from '@/shared/types/ai.type'
import type { AssistantMemory } from '../../hooks/use-assistant-memory'
import { addressText } from '../../assistant.util'

/** Chủ đề theo thứ tự hiện (như "topics" trong bộ nhớ của Claude, research 2026-11-17-memory-v2) */
const TOPIC_ORDER = ['Xưng hô', 'Cách muốn được trả lời', 'Vai trò và công việc', 'Chủ đề hay hỏi', 'Góp ý đã sửa']
const KIND_TOPIC: Record<MemoryItem['kind'], string> = {
  address: 'Xưng hô',
  preference: 'Cách muốn được trả lời',
  fact: 'Vai trò và công việc',
  correction: 'Góp ý đã sửa',
  habit: 'Chủ đề hay hỏi'
}

const topicOf = (item: MemoryItem) => item.topic || KIND_TOPIC[item.kind]
/** Nội dung hiển thị: bỏ "Người dùng dặn:", bỏ số lần ở thói quen (đã ghi ở dòng nguồn), viết hoa chữ đầu */
const plain = (content: string) => {
  const text = content.replace(/^Người dùng dặn:\s*/, '').replace(/\s*\(\d+ lần, \d+ cuộc trò chuyện\)$/, '')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

interface MemoryDialogProps {
  open: boolean
  onClose: () => void
  memory: AssistantMemory
}

/**
 * "Trợ lý nhớ gì về tôi": trợ lý tự ghi nhớ trong lúc trò chuyện (lời dặn, góp ý, thói quen rút từ nhiều cuộc trò
 * chuyện); trang này để XEM theo chủ đề và sửa/xóa khi cần (như ChatGPT, Claude). Chỉ tài khoản đang đăng nhập thấy.
 */
const MemoryDialog = ({ open, onClose, memory }: MemoryDialogProps) => {
  const confirm = useConfirm()
  const toast = useToast()
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const overview = memory.overview
  const address = overview?.address
  const items = overview?.items ?? []
  const groups = TOPIC_ORDER.map((topic) => ({ topic, items: items.filter((i) => topicOf(i) === topic) })).filter(
    (g) => g.items.length > 0
  )

  const act = async (action: () => Promise<string | null>, done?: string) => {
    setBusy(true)
    const failed = await action()
    setBusy(false)
    if (failed) toast.danger(failed)
    else if (done) toast.success(done)
    return !failed
  }

  const clearAll = async () => {
    const ok = await confirm({
      title: 'Xóa toàn bộ bộ nhớ?',
      description:
        'Trợ lý sẽ quên cách xưng hô, sở thích, thói quen và các lần sửa của tài khoản này. Không khôi phục được.',
      confirmText: 'Xóa tất cả',
      cancelText: 'Hủy',
      tone: 'danger'
    })
    if (ok) await act(memory.clear, 'Đã xóa toàn bộ bộ nhớ')
  }

  const source = (item: MemoryItem) => {
    if (item.kind === 'habit' && item.evidence?.count)
      return `Rút ra từ ${item.evidence.count} câu hỏi trong ${item.evidence.sessions ?? 2} cuộc trò chuyện`
    if (item.quote && item.kind !== 'address') return `${addressText('Anh/chị đã nói', address)}: "${item.quote}"`
    return null
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title='Trợ lý nhớ gì về tôi'
      description={addressText(
        'Trợ lý tự ghi nhớ trong lúc trò chuyện: lời anh/chị dặn, góp ý khi bấm "Cần xem lại" và thói quen lặp lại ở nhiều cuộc trò chuyện. Chỉ tài khoản này thấy được.',
        address
      )}
      icon='bulb'
      size='lg'
      footer={
        <div className='flex w-full items-center justify-between gap-2'>
          <Button variant='danger-ghost' onClick={() => void clearAll()} disabled={busy || items.length === 0}>
            Xóa tất cả
          </Button>
          <Button onClick={onClose}>Đóng</Button>
        </div>
      }
    >
      <div className='flex flex-col gap-4'>
        <Switch
          label='Cho trợ lý ghi nhớ'
          checked={overview?.enabled ?? true}
          disabled={busy || !overview}
          onChange={(e) => void act(() => memory.setEnabled(e.target.checked))}
        />
        {groups.length === 0 ? (
          <p className='text-text-muted text-sm'>
            {addressText(
              'Chưa ghi nhớ điều gì. Cứ trò chuyện bình thường, hoặc dặn "nhớ giúp tôi là …", trợ lý sẽ tự ghi nhớ.',
              address
            )}
          </p>
        ) : (
          groups.map((g) => (
            <section key={g.topic} aria-label={g.topic} className='flex flex-col gap-1.5'>
              <h3 className='text-text-strong text-sm font-semibold'>{g.topic}</h3>
              <ul className='flex flex-col gap-1.5'>
                {g.items.map((item) => (
                  <li
                    key={item.id}
                    className='border-border-default flex items-start gap-3 rounded-lg border px-3 py-2'
                  >
                    <div className='min-w-0 flex-1'>
                      {editing?.id === item.id ? (
                        <form
                          className='flex gap-2'
                          onSubmit={(e) => {
                            e.preventDefault()
                            void act(() => memory.edit(item.id, editing.text.trim()), 'Đã sửa').then(
                              (ok) => ok && setEditing(null)
                            )
                          }}
                        >
                          <Input
                            aria-label='Nội dung ghi nhớ'
                            value={editing.text}
                            maxLength={500}
                            onChange={(e) => setEditing({ id: item.id, text: e.target.value })}
                          />
                          <Button size='sm' variant='primary' type='submit' disabled={busy || !editing.text.trim()}>
                            Lưu
                          </Button>
                          <Button size='sm' onClick={() => setEditing(null)}>
                            Hủy
                          </Button>
                        </form>
                      ) : (
                        <>
                          <p className='text-text-strong text-sm'>{plain(item.content)}</p>
                          {source(item) && <p className='text-text-muted mt-0.5 text-xs'>{source(item)}</p>}
                        </>
                      )}
                    </div>
                    {editing?.id !== item.id && (
                      <span className='flex shrink-0 gap-0.5'>
                        {item.kind !== 'address' && item.kind !== 'habit' && (
                          <IconButton
                            icon='edit'
                            size='sm'
                            label={`Sửa "${plain(item.content)}"`}
                            tooltip={false}
                            disabled={busy}
                            onClick={() => setEditing({ id: item.id, text: item.content })}
                          />
                        )}
                        <IconButton
                          icon='delete'
                          size='sm'
                          variant='danger-ghost'
                          label={`Xóa "${plain(item.content)}"`}
                          tooltip={false}
                          disabled={busy}
                          onClick={() => void act(() => memory.remove(item.id), 'Đã xóa')}
                        />
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          ))
        )}
      </div>
    </Dialog>
  )
}

export default MemoryDialog
