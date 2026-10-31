import type { CitationItem } from './CitationList';
export interface AIMessageProps {
  role?: 'user' | 'assistant';
  author?: React.ReactNode;
  /** HH:mm */
  time?: string;
  /** Answer outcome — drives the status badge */
  status?: 'answered' | 'needs_clarification' | 'insufficient_evidence' | 'out_of_scope' | 'error';
  citations?: CitationItem[];
  onCitation?: (c: CitationItem) => void;
  /** Answer prose (p, ul, strong, CitationRef) */
  children?: React.ReactNode;
  /** Structured blocks after the prose: ClarificationCard, CalculationCard, LimitationNote, AISuggestion */
  extra?: React.ReactNode;
  feedback?: boolean;
  onFeedback?: (helpful: boolean) => void;
}
export declare function AIMessage(props: AIMessageProps): JSX.Element;
