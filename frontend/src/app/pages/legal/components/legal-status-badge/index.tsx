import { Badge } from '@/shared/design-system'
import type { LegalEffectiveStatus, LegalVersionStatus } from '@/shared/types/legal.type'
import { DOCUMENT_STATUS_META, VERSION_STATUS_META } from '../../legal.constant'

/** Nhãn trạng thái hiệu lực của văn bản (trạng thái tính theo hôm nay, không phải trạng thái lưu) */
export const LegalStatusBadge = ({ status }: { status: LegalEffectiveStatus }) => {
  const meta = DOCUMENT_STATUS_META[status] ?? DOCUMENT_STATUS_META.active
  return (
    <Badge tone={meta.tone} icon={meta.icon} size='sm'>
      {meta.label}
    </Badge>
  )
}

export const LegalVersionBadge = ({ status }: { status: LegalVersionStatus }) => {
  const meta = VERSION_STATUS_META[status]
  return (
    <Badge tone={meta.tone} icon={meta.icon} size='sm'>
      {meta.label}
    </Badge>
  )
}
