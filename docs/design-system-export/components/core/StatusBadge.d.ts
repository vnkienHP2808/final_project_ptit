export interface StatusBadgeProps {
  /** Domain the status belongs to */
  kind: 'invoice' | 'payment' | 'stocktake' | 'bank' | 'purchase' | 'leave' | 'stock' | 'ai';
  /** Backend status code, e.g. 'PENDING_APPROVAL', 'AMOUNT_MISMATCH', 'needs_clarification' */
  status: string;
  size?: 'sm' | 'md';
  /** Override the Vietnamese label */
  label?: string;
}
export declare function StatusBadge(props: StatusBadgeProps): JSX.Element;
