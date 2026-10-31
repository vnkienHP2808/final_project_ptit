import type { IconName } from '../core/Icon';
export type RoleCode = 'ADMIN' | 'OWNER' | 'ACCOUNTANT' | 'SALES_STAFF' | 'WAREHOUSE_STAFF' | 'HR_STAFF';
export interface NavItem {
  key: string;
  label: string;
  icon?: IconName;
  /** Small count pill (records needing attention) */
  count?: number;
  /** Roles allowed to see the item; omit = everyone */
  roles?: RoleCode[];
  /** Marks the AI assistant destination (cyan icon) */
  ai?: boolean;
}
export interface NavSection { title?: string; items: NavItem[]; }
/**
 * Dark slate primary navigation with grouped, role-filtered destinations.
 * @startingPoint section="Navigation" subtitle="App shell: sidebar + top bar + page header" viewport="1200x640"
 */
export interface SidebarProps {
  sections: NavSection[];
  activeKey?: string;
  onNavigate?: (key: string) => void;
  /** Current user's role — items whose roles exclude it are hidden */
  role?: RoleCode;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  /** Path to assets/smallbiz-mark.png relative to the page */
  logoSrc?: string;
  productName?: string;
  /** Business name under the product name */
  workspaceName?: string;
}
export declare function Sidebar(props: SidebarProps): JSX.Element;
