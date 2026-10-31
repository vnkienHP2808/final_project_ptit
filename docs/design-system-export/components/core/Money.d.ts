/** VND amount, Vietnamese grouping: 1.250.000 đ */
export interface MoneyProps {
  value: number | null | undefined;
  /** Currency suffix; default 'đ'. Pass null to omit (e.g. inside a column titled "Thành tiền (đ)") */
  unit?: string | null;
  /** Prefix + on positive values (deltas, debts paid) */
  signed?: boolean;
  /** 1,2 tr / 3,45 tỷ — dashboards only, never on invoices */
  compact?: boolean;
  /** 'auto' colours by sign; positive/negative force a colour */
  tone?: 'none' | 'auto' | 'positive' | 'negative';
  strong?: boolean;
  className?: string;
  style?: React.CSSProperties;
}
export declare function Money(props: MoneyProps): JSX.Element;
