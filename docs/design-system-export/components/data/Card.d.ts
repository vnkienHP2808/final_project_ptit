import type { IconName } from '../core/Icon';
export interface CardProps {
  title?: React.ReactNode;
  subtitle?: React.ReactNode;
  icon?: IconName;
  actions?: React.ReactNode;
  footer?: React.ReactNode;
  /** Remove body padding — for tables */
  flush?: boolean;
  className?: string;
  style?: React.CSSProperties;
  children?: React.ReactNode;
}
export declare function Card(props: CardProps): JSX.Element;
