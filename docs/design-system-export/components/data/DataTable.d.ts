export interface DataColumn<T = any> {
  key: string;
  title: React.ReactNode;
  /** 'num' = right-aligned tabular figures (money, quantity) */
  align?: 'left' | 'right' | 'center' | 'num';
  width?: number | string;
  sortable?: boolean;
  render?: (row: T) => React.ReactNode;
}
/**
 * Dense, scannable records table with selection, sorting, skeleton loading and empty slot.
 * @startingPoint section="Data" subtitle="Searchable product table with filters and pagination" viewport="1000x560"
 */
export interface DataTableProps<T = any> {
  columns: DataColumn<T>[];
  rows: T[];
  /** Field name or function returning the server id — never the index */
  rowKey?: string | ((row: T) => string | number);
  loading?: boolean;
  loadingRows?: number;
  /** Rendered when rows is empty — pass <StateView kind="empty" compact …/> */
  empty?: React.ReactNode;
  selectable?: boolean;
  selected?: Array<string | number>;
  onSelectChange?: (keys: Array<string | number>) => void;
  onRowClick?: (row: T) => void;
  sort?: { key: string; dir: 'asc' | 'desc' };
  onSort?: (sort: { key: string; dir: 'asc' | 'desc' }) => void;
  /** 40px rows instead of 52px */
  compact?: boolean;
  stickyHeader?: boolean;
  maxHeight?: number | string;
}
export declare function DataTable<T = any>(props: DataTableProps<T>): JSX.Element;
