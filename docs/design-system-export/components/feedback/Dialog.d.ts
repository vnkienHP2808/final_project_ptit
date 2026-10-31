import type { IconName } from '../core/Icon';
export interface DialogProps {
  open?: boolean;
  title: React.ReactNode;
  description?: React.ReactNode;
  icon?: IconName;
  /** Colours the icon tile; use 'danger' for delete/cancel confirmations */
  tone?: 'info' | 'warning' | 'danger';
  /** sm 420 · md 560 · lg 760 */
  size?: 'sm' | 'md' | 'lg';
  /** Buttons, right-aligned: secondary "Hủy" then the primary action */
  footer?: React.ReactNode;
  onClose?: () => void;
  /** Position inside nearest relative parent instead of the viewport (previews) */
  inline?: boolean;
  children?: React.ReactNode;
}
export declare function Dialog(props: DialogProps): JSX.Element | null;
