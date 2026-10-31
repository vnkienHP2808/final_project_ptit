import type { IconName } from '../core/Icon';
export interface InputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'size' | 'prefix'> {
  size?: 'sm' | 'md' | 'lg';
  /** Leading icon, e.g. 'search', 'barcode' */
  icon?: IconName;
  /** Text affix before the value */
  prefix?: React.ReactNode;
  /** Text affix after the value, e.g. 'đ', '%', 'kg' */
  suffix?: React.ReactNode;
  error?: boolean;
  /** Right-aligned tabular figures for quantities and money */
  numeric?: boolean;
  clearable?: boolean;
  onClear?: () => void;
  inputStyle?: React.CSSProperties;
}
export declare function Input(props: InputProps): JSX.Element;
