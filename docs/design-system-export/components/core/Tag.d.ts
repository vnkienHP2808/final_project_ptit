import type { IconName } from './Icon';
/** Square-cornered label for attributes (category, VAT rate, unit, role) or removable filter chips. */
export interface TagProps {
  tone?: 'success' | 'warning' | 'danger' | 'info' | 'neutral' | 'attention' | 'ai';
  icon?: IconName;
  /** Renders a close button — use for active filter chips */
  onRemove?: () => void;
  className?: string;
  children?: React.ReactNode;
}
export declare function Tag(props: TagProps): JSX.Element;
