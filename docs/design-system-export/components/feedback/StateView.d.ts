import type { IconName } from '../core/Icon';
/** Empty, no-results, error, permission, loading and offline states for pages, tables and panels. */
export interface StateViewProps {
  kind?: 'empty' | 'no-results' | 'error' | 'permission' | 'loading' | 'offline';
  title?: React.ReactNode;
  description?: React.ReactNode;
  icon?: IconName;
  actions?: React.ReactNode;
  /** Technical reference shown in mono, e.g. error code */
  code?: string;
  compact?: boolean;
}
export declare function StateView(props: StateViewProps): JSX.Element;
