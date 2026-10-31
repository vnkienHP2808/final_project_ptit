export interface PaginationProps {
  /** 1-based page */
  page: number;
  pageSize: number;
  total: number;
  /** Noun for the range label, e.g. 'sản phẩm', 'hóa đơn' */
  unit?: string;
  onChange?: (page: number) => void;
}
export declare function Pagination(props: PaginationProps): JSX.Element;
