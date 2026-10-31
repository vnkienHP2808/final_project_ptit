export interface CalcRow { /** '+', '−', '×', '=' */ op?: string; label: React.ReactNode; note?: React.ReactNode; value: number | React.ReactNode; }
export interface CalculationCardProps {
  title?: React.ReactNode;
  /** Badge — "Ước tính", "Theo dữ liệu kỳ 3/2026" */
  basis?: React.ReactNode;
  rows: CalcRow[];
  result?: { label: React.ReactNode; value: number | React.ReactNode };
  /** Assumptions behind the figure */
  note?: React.ReactNode;
}
export declare function CalculationCard(props: CalculationCardProps): JSX.Element;
