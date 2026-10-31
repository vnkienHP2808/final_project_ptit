export interface DescriptionItem { label: React.ReactNode; value?: React.ReactNode; }
export interface DescriptionListProps {
  items: DescriptionItem[];
  /** rows = label left / value right; stacked = label above value in a responsive grid */
  layout?: 'rows' | 'stacked';
  columns?: 1 | 2;
}
export declare function DescriptionList(props: DescriptionListProps): JSX.Element;
