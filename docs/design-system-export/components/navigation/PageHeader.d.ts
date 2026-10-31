export interface PageHeaderProps {
  title: React.ReactNode;
  /** One sentence on what the page manages */
  description?: React.ReactNode;
  /** Inline after the title — count Tag or StatusBadge */
  meta?: React.ReactNode;
  /** Right-aligned buttons; primary action last */
  actions?: React.ReactNode;
  children?: React.ReactNode;
}
export declare function PageHeader(props: PageHeaderProps): JSX.Element;
