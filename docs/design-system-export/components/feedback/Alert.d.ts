import type { IconName } from '../core/Icon';
export interface AlertProps {
  tone?: 'success' | 'warning' | 'danger' | 'info' | 'neutral';
  title?: React.ReactNode;
  children?: React.ReactNode;
  actions?: React.ReactNode;
  icon?: IconName;
  onClose?: () => void;
}
export declare function Alert(props: AlertProps): JSX.Element;
