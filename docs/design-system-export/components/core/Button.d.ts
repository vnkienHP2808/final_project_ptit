import type { IconName } from './Icon';
/**
 * Action button. One primary per view region; verbs in Vietnamese ("Lưu", "Thêm sản phẩm").
 * @startingPoint section="Core" subtitle="Primary, secondary, ghost, danger and AI buttons" viewport="700x320"
 */
export interface ButtonProps {
  variant?: 'primary' | 'secondary' | 'ghost' | 'subtle' | 'danger' | 'danger-ghost' | 'ai' | 'link';
  size?: 'sm' | 'md' | 'lg';
  /** Leading icon name */
  icon?: IconName;
  /** Trailing icon name (e.g. 'down' for menus, 'arrow-right') */
  iconRight?: IconName;
  /** Shows a spinner and disables the button — use while submitting */
  loading?: boolean;
  block?: boolean;
  disabled?: boolean;
  href?: string;
  type?: 'button' | 'submit' | 'reset';
  onClick?: (e: React.MouseEvent) => void;
  className?: string;
  children?: React.ReactNode;
}
export declare function Button(props: ButtonProps): JSX.Element;
