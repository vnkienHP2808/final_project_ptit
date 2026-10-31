export interface Crumb { label: React.ReactNode; href?: string; onClick?: () => void; }
export interface BreadcrumbsProps { items: Crumb[]; }
export declare function Breadcrumbs(props: BreadcrumbsProps): JSX.Element;
