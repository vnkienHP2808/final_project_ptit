export interface ToastProps {
  tone?: 'success' | 'warning' | 'danger' | 'info';
  title: React.ReactNode;
  description?: React.ReactNode;
  action?: React.ReactNode;
  onClose?: () => void;
}
export declare function Toast(props: ToastProps): JSX.Element;
export interface ToastStackProps { children?: React.ReactNode; /** Static positioning for previews */ inline?: boolean; }
export declare function ToastStack(props: ToastStackProps): JSX.Element;
