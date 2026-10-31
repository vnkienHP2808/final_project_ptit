import type { IconName } from '../core/Icon';
export interface SelectOption { value: string | number; label: string; }
export interface SelectProps extends Omit<React.SelectHTMLAttributes<HTMLSelectElement>, 'size'> {
  options: Array<SelectOption | string>;
  /** Empty first option, e.g. 'Tất cả nhóm' */
  placeholder?: string;
  size?: 'sm' | 'md' | 'lg';
  error?: boolean;
  icon?: IconName;
}
export declare function Select(props: SelectProps): JSX.Element;
