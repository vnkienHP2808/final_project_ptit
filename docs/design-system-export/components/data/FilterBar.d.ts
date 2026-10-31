export interface FilterChip { key: string; label: React.ReactNode; onRemove?: () => void; }
export interface FilterBarProps {
  /** Search Input, Select filters, SegmentedControl… each wrapped in Field for a label */
  children?: React.ReactNode;
  actions?: React.ReactNode;
  /** Active filters shown as removable chips */
  chips?: FilterChip[];
  onReset?: () => void;
  /** e.g. "248 sản phẩm" */
  resultLabel?: React.ReactNode;
}
export declare function FilterBar(props: FilterBarProps): JSX.Element;
