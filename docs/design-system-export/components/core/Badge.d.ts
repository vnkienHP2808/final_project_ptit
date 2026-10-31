import type { IconName } from './Icon';
/** Pill status indicator — the state of a record (paid, pending, rejected…). */
export interface BadgeProps {
  tone?: 'success' | 'warning' | 'danger' | 'info' | 'neutral' | 'attention' | 'ai';
  /** Leading dot (default true); ignored when icon is set */
  dot?: boolean;
  icon?: IconName;
  size?: 'sm' | 'md';
  className?: string;
  children?: React.ReactNode;
}
export declare function Badge(props: BadgeProps): JSX.Element;
