import { useState } from 'react'
import { Icon } from '@/shared/design-system'
import type { ChatMemory, MemoryItem } from '@/shared/types/ai.type'

interface MemoryChipsProps {
  /** Từ câu trả lời: điều vừa ghi nhớ/quên theo lệnh và ký ức đã dùng */
  memory?: ChatMemory | null
  /** Điều trợ lý tự học ngầm sau câu trả lời này (phát hiện khi tải lại bộ nhớ) */
  learned?: MemoryItem[]
  onUndo: (id: string) => void
  onOpenMemory: () => void
  onOpenSession?: (sessionId: string) => void
}

const plain = (content: string) => content.replace(/^Người dùng dặn:\s*/, '')

/**
 * Bộ nhớ hiện ra ngay dưới câu trả lời (research 2026-11-17-memory-v2, như "Memory updated" / "Memory sources" của
 * ChatGPT): "Đã ghi nhớ: …" kèm Hoàn tác, "Đã quên: …", và "Dùng ký ức" bấm vào để xem câu trả lời dựa vào gì.
 */
const MemoryChips = ({ memory, learned = [], onUndo, onOpenMemory, onOpenSession }: MemoryChipsProps) => {
  const [open, setOpen] = useState(false)
  const [undone, setUndone] = useState<string[]>([])
  const saved = [
    ...(memory?.saved ?? []).map((s) => ({ id: s.id, content: s.content })),
    ...learned.filter((l) => !(memory?.saved ?? []).some((s) => s.id === l.id))
  ].filter((s) => !undone.includes(s.id))
  const used = memory?.used
  const usedCount =
    (used?.notes.length ?? 0) + (used?.habits.length ?? 0) + (used?.history.length ?? 0) + (used?.cases ?? 0)
  if (!saved.length && !memory?.forgotten.length && !usedCount) return null
  const usedParts = [
    used?.notes.length ? `${used.notes.length} ghi nhớ` : null,
    used?.habits.length ? `${used.habits.length} thói quen` : null,
    used?.history.length ? `${used.history.length} cuộc trò chuyện cũ` : null,
    used?.cases ? `${used.cases} ca chuyên gia đã sửa` : null
  ].filter(Boolean)

  return (
    <div className='sb-memchips'>
      {saved.map((s) => (
        <span key={s.id} className='sb-memchip sb-memchip--saved' role='status'>
          <Icon name='check-circle' size={12} />
          <span className='sb-memchip__text'>Đã ghi nhớ: {plain(s.content)}</span>
          <button
            type='button'
            className='sb-memchip__act'
            onClick={() => {
              setUndone((list) => [...list, s.id])
              onUndo(s.id)
            }}
          >
            Hoàn tác
          </button>
          <button type='button' className='sb-memchip__act' onClick={onOpenMemory}>
            Xem bộ nhớ
          </button>
        </span>
      ))}
      {memory?.forgotten.map((f) => (
        <span key={f} className='sb-memchip' role='status'>
          <Icon name='delete' size={12} />
          <span className='sb-memchip__text'>Đã quên: {f}</span>
        </span>
      ))}
      {usedCount > 0 && used && (
        <div className='sb-memused'>
          <button
            type='button'
            className='sb-memchip sb-memchip--used'
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
          >
            <Icon name='bulb' size={12} />
            <span className='sb-memchip__text'>Dùng ký ức: {usedParts.join(' · ')}</span>
            <Icon name={open ? 'up' : 'down'} size={10} />
          </button>
          {open && (
            <ul className='sb-memused__list'>
              {[...used.notes, ...used.habits].map((n, i) => (
                <li key={i}>{plain(n)}</li>
              ))}
              {used.history.map((h) => (
                <li key={h.session_id}>
                  Cuộc trò chuyện {h.date}:{' '}
                  {onOpenSession ? (
                    <button type='button' className='sb-memchip__link' onClick={() => onOpenSession(h.session_id)}>
                      {h.title || 'mở lại'}
                    </button>
                  ) : (
                    h.title
                  )}
                </li>
              ))}
              {used.cases > 0 && <li>Câu hỏi tương tự từng được chuyên gia sửa: trợ lý đã tránh lặp lại lỗi.</li>}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

export default MemoryChips
