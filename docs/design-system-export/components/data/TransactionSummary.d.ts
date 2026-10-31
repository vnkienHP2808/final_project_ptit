export interface SummaryLine { label: React.ReactNode; value: number | React.ReactNode; /** Indented smaller row, e.g. VAT breakdown */ sub?: boolean; tone?: 'positive' | 'negative'; }
export interface TransactionSummaryProps {
  lines: SummaryLine[];
  total?: { label: React.ReactNode; value: number | React.ReactNode };
  meta?: React.ReactNode;
}
export declare function TransactionSummary(props: TransactionSummaryProps): JSX.Element;
