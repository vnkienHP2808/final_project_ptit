import { useState } from 'react'
import { isAxiosError } from 'axios'
import { Button, Icon, useToast } from '@/shared/design-system'
import aiService from '@/shared/services/ai.service'
import type { ActionCard } from '@/shared/types/ai.type'
import { ERP_ACTION_EVENT, type ErpActionDetail } from './erp-action-event'

interface ActionCardsProps {
  cards?: ActionCard[]
}

const STATUS_TEXT: Partial<Record<ActionCard['status'], string>> = {
  expired: 'Đã hết hạn, hỏi lại để có đề xuất mới',
  dismissed: 'Đã bỏ qua',
  superseded: 'Đã thay bằng đề xuất mới',
  claimed: 'Đang xử lý…',
  undo_claimed: 'Đang hoàn tác…',
  stale: 'Dữ liệu đã thay đổi sau khi đề xuất, chưa ghi',
  failed: 'Không thực hiện được',
  undone: 'Đã hoàn tác'
}

const ERROR_TEXT: Record<string, string> = {
  role_forbidden: 'Tài khoản không có quyền thực hiện thao tác này',
  expired: 'Đề xuất đã hết hạn',
  undo_expired: 'Đã quá thời hạn hoàn tác',
  ai_unavailable: 'Trợ lý chưa phản hồi, thử lại sau'
}

const SYNC_NOTE = ' — đang đồng bộ với Trợ lý'

const time = (iso?: string | null) =>
  iso
    ? new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' })
    : ''

const isPast = (iso?: string | null) => !iso || new Date(iso).getTime() <= Date.now()

const shownStatus = (card: ActionCard): ActionCard['status'] =>
  card.status === 'proposed' && isPast(card.expires_at) ? 'expired' : card.status

type Op = 'confirm' | 'dismiss' | 'undo'

const ActionCardItem = ({ initial }: { initial: ActionCard }) => {
  const toast = useToast()
  const [card, setCard] = useState(initial)
  const [busy, setBusy] = useState<Op | null>(null)
  const status = shownStatus(card)
  const sync = card.sync_pending ? SYNC_NOTE : ''

  const run = async (op: Op) => {
    setBusy(op)
    try {
      const call =
        op === 'confirm' ? aiService.confirmAction : op === 'undo' ? aiService.undoAction : aiService.dismissAction
      const { data } = await call(card.id)
      setCard(data)
      if (op !== 'dismiss' && (data.status === 'applied' || data.status === 'undone')) {
        // The ERP changed: pages showing it (company profile, product detail) load it again
        window.dispatchEvent(
          new CustomEvent<ErpActionDetail>(ERP_ACTION_EVENT, { detail: { kind: data.kind, id: data.id } })
        )
      }
    } catch (e) {
      const code = isAxiosError(e) ? (e.response?.data as { code?: string } | undefined)?.code : undefined
      if (isAxiosError(e) && e.response?.status === 409) {
        try {
          setCard((await aiService.getAction(card.id)).data)
        } catch {
          /* keep the old card */
        }
      }
      toast.danger((code && ERROR_TEXT[code]) || 'Không thực hiện được, thử lại sau')
    } finally {
      setBusy(null)
    }
  }

  return (
    <li className='border-border-subtle rounded-lg border px-3 py-2' aria-label={`Đề xuất ${card.label}`}>
      <div className='text-text-strong flex items-center gap-1.5 text-sm font-semibold'>
        <Icon name='edit' size={13} />
        {card.title}
      </div>
      <dl className='mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs'>
        {card.changes.map((c) => (
          <div key={c.field} className='contents'>
            <dt className='text-text-secondary'>{c.label}</dt>
            <dd>
              <span>{c.before}</span> <span aria-hidden>→</span> <span className='font-semibold'>{c.after}</span>
            </dd>
          </div>
        ))}
      </dl>
      {card.evidence.length > 0 && (
        <div className='text-text-secondary mt-1 text-xs'>
          Căn cứ: {card.evidence.map((e) => [e.structure_path, e.document_number].filter(Boolean).join(' ')).join('; ')}
        </div>
      )}
      <div className='mt-2 flex flex-wrap items-center gap-2 text-xs'>
        {status === 'proposed' && (
          <>
            <Button
              size='sm'
              variant='primary'
              loading={busy === 'confirm'}
              disabled={busy !== null}
              onClick={() => run('confirm')}
            >
              Xác nhận
            </Button>
            <Button
              size='sm'
              variant='ghost'
              loading={busy === 'dismiss'}
              disabled={busy !== null}
              onClick={() => run('dismiss')}
            >
              Bỏ qua
            </Button>
            <span className='text-text-secondary'>Hết hạn lúc {time(card.expires_at)}</span>
          </>
        )}
        {status === 'applied' && (
          <>
            <span className='text-text-strong'>
              Đã áp dụng{card.result_detail ? ` (${card.result_detail})` : ''}
              {sync}
            </span>
            {!isPast(card.undo_until) && (
              <Button
                size='sm'
                variant='ghost'
                loading={busy === 'undo'}
                disabled={busy !== null}
                onClick={() => run('undo')}
              >
                Hoàn tác
              </Button>
            )}
          </>
        )}
        {status !== 'proposed' && status !== 'applied' && (
          <span className='text-text-secondary'>
            {STATUS_TEXT[status]}
            {card.result_detail && status !== 'dismissed' ? `: ${card.result_detail}` : ''}
            {sync}
          </span>
        )}
        {(status === 'claimed' || status === 'undo_claimed') && (
          // Java may have written the ERP but not reported back; pressing again heals after the claim lease
          <Button
            size='sm'
            variant='ghost'
            loading={busy === 'confirm' || busy === 'undo'}
            disabled={busy !== null}
            onClick={() => run(status === 'claimed' ? 'confirm' : 'undo')}
          >
            Thử lại
          </Button>
        )}
      </div>
    </li>
  )
}

/** Đề xuất thao tác ERP của Trợ lý (spec AI 2026-11-21-agent-confirmed-actions §7): chỉ chạy khi người dùng xác nhận. */
const ActionCards = ({ cards = [] }: ActionCardsProps) => {
  if (!cards.length) return null
  return (
    <section className='mt-1' aria-label='Đề xuất thao tác'>
      <ul className='flex flex-col gap-2'>
        {cards.map((c) => (
          <ActionCardItem key={c.id} initial={c} />
        ))}
      </ul>
    </section>
  )
}

export default ActionCards
