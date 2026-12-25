import { Badge } from './Badge'
import { STATUS_MAP, type StatusKind } from './status-map'

export interface StatusBadgeProps {
  /** Domain the status belongs to */
  kind: StatusKind
  /** Backend status code, e.g. 'PENDING_APPROVAL', 'AMOUNT_MISMATCH', 'needs_clarification' */
  status: string
  size?: 'sm' | 'md'
  /** Override the Vietnamese label */
  label?: string
}

export function StatusBadge({ kind, status, size, label }: StatusBadgeProps) {
  const entry = STATUS_MAP[kind]?.[status] ?? [status, 'neutral']
  return (
    <Badge tone={entry[1]} size={size}>
      {label || entry[0]}
    </Badge>
  )
}
