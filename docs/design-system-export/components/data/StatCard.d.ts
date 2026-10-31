import type { IconName } from '../core/Icon';
export interface StatCardProps {
  label: React.ReactNode;
  /** Pre-formatted figure, e.g. Money.format(v, { unit: null }) */
  value: React.ReactNode;
  unit?: string;
  icon?: IconName;
  /** Percent number (sign drives colour) or a custom node */
  delta?: number | React.ReactNode;
  deltaLabel?: React.ReactNode;
  /** Override colour direction — e.g. costs going up = 'down' */
  trend?: 'up' | 'down' | 'flat';
  footer?: React.ReactNode;
  onClick?: () => void;
}
export declare function StatCard(props: StatCardProps): JSX.Element;
