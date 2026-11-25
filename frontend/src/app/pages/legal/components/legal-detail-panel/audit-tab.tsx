import { useEffect, useState } from 'react'
import { Alert, DateText, Skeleton, StateView } from '@/shared/design-system'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import legalService from '@/shared/services/legal.service'
import type { LegalAuditEntry } from '@/shared/types/legal.type'
import { AUDIT_ACTION_LABELS } from '../../legal.constant'
import { legalErrorMessage } from '../../legal.util'

const roleText = (roles: string[]) => roles.map((r) => ROLE_LABELS[r as keyof typeof ROLE_LABELS] ?? r).join(', ')

/** Ai đã làm gì với văn bản, mới nhất trước (GET /ai/admin/audit?document_id=) */
const AuditTab = ({ documentId, reloadKey }: { documentId: string; reloadKey: unknown }) => {
  const [items, setItems] = useState<LegalAuditEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    legalService
      .audit(documentId)
      .then(({ data }) => {
        if (cancelled) return
        setItems(data.items)
        setError(null)
      })
      .catch((e) => !cancelled && setError(legalErrorMessage(e)))
    return () => {
      cancelled = true
    }
  }, [documentId, reloadKey])

  if (error)
    return (
      <Alert tone='danger' title='Không tải được nhật ký'>
        {error}
      </Alert>
    )
  if (!items) return <Skeleton height={120} />
  if (!items.length)
    return (
      <StateView
        compact
        kind='empty'
        title='Chưa có thao tác nào'
        description='Văn bản nạp sẵn từ bộ dữ liệu ban đầu không có nhật ký.'
      />
    )
  return (
    <ol className='border-border-subtle flex flex-col border-l pl-4'>
      {items.map((e) => (
        <li key={e.id} className='relative pb-4 last:pb-0'>
          <span className='bg-border-strong absolute top-1.5 -left-[21px] h-2 w-2 rounded-full' aria-hidden />
          <p className='text-text-strong text-sm font-medium'>{AUDIT_ACTION_LABELS[e.action] ?? e.action}</p>
          <p className='text-text-muted text-xs'>
            <DateText value={e.created_at} mode='datetime' /> · tài khoản #{e.actor_id}
            {e.actor_roles.length ? ` (${roleText(e.actor_roles)})` : ''}
          </p>
          {e.reason && <p className='text-text-secondary mt-0.5 text-sm'>Lý do: {e.reason}</p>}
        </li>
      ))}
    </ol>
  )
}

export default AuditTab
