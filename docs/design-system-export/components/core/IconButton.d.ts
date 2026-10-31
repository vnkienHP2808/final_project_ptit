import type { IconName } from './Icon';
export interface IconButtonProps {
  icon: IconName;
  /** Required accessible label; also shown as tooltip */
  label: string;
  variant?: 'ghost' | 'secondary' | 'primary' | 'danger-ghost' | 'ai';
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
  /** Show label as hover tooltip (default true) */
  tooltip?: boolean;
  disabled?: boolean;
  onClick?: (e: React.MouseEvent) => void;
  className?: string;
}
export declare function IconButton(props: IconButtonProps): JSX.Element;
