export interface TopBarProps {
  /** Usually <Breadcrumbs/> */
  title?: React.ReactNode;
  children?: React.ReactNode;
  /** Global search input */
  search?: React.ReactNode;
  /** Icon buttons: notifications, AI panel toggle */
  actions?: React.ReactNode;
  /** name + Vietnamese role label, e.g. { name: 'Trần Thu Hà', role: 'Kế toán' } */
  user?: { name: string; role: string };
  onUserClick?: () => void;
}
export declare function TopBar(props: TopBarProps): JSX.Element;
