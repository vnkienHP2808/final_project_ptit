import { Badge } from '@/shared/design-system'
import type { TaxAlertSeverity, TaxAlertStatus } from '@/shared/types/tax-alert.type'
import { SEVERITY_META, STATUS_META } from '../../tax-alert.constant'

const SeverityBadge = ({ severity }: { severity: TaxAlertSeverity }) => {
  const meta = SEVERITY_META[severity]
  return (
    <Badge tone={meta.tone} icon={meta.icon}>
      {meta.label}
    </Badge>
  )
}

const AlertStatusBadge = ({ status }: { status: TaxAlertStatus }) => {
  const meta = STATUS_META[status]
  return (
    <Badge tone={meta.tone} dot>
      {meta.label}
    </Badge>
  )
}

export { AlertStatusBadge, SeverityBadge }
