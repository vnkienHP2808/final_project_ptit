export interface ClarificationCardProps {
  question: React.ReactNode;
  /** Quick-reply choices */
  options?: Array<string | { value: string; label: string }>;
  value?: string;
  onSelect?: (value: string) => void;
  hint?: React.ReactNode;
}
export declare function ClarificationCard(props: ClarificationCardProps): JSX.Element;
