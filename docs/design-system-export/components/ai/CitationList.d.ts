export interface CitationItem {
  id?: string;
  /** Display number matching inline refs */
  n?: number;
  /** Document number + title, e.g. "Nghị định 72/2024/NĐ-CP" */
  document: React.ReactNode;
  /** Article/clause, e.g. "Điều 1, khoản 1" */
  location?: React.ReactNode;
  /** "Còn hiệu lực" | "Hết hiệu lực" | "Sắp có hiệu lực" */
  validity?: string;
}
export interface CitationListProps { citations: CitationItem[]; onOpen?: (c: CitationItem) => void; label?: React.ReactNode; }
export declare function CitationList(props: CitationListProps): JSX.Element | null;
export interface CitationRefProps { n: number; onClick?: () => void; }
/** Inline numbered reference inside answer text */
export declare function CitationRef(props: CitationRefProps): JSX.Element;
