/**
 * Right-side (400px) assistant conversation panel, or the body of the dedicated assistant page.
 * @startingPoint section="AI assistant" subtitle="Contextual tax & accounting assistant panel" viewport="1200x720"
 */
export interface AIPanelProps {
  /** panel = 400px right rail with header; page = fills the assistant page */
  variant?: 'panel' | 'page';
  title?: React.ReactNode;
  subtitle?: React.ReactNode;
  /** ContextChip(s) describing what is being discussed */
  context?: React.ReactNode;
  actions?: React.ReactNode;
  onClose?: () => void;
  /** Open the full assistant page with this conversation */
  onExpand?: () => void;
  /** Usually <Composer/> */
  composer?: React.ReactNode;
  disclaimer?: React.ReactNode;
  style?: React.CSSProperties;
  /** AIMessage list */
  children?: React.ReactNode;
}
export declare function AIPanel(props: AIPanelProps): JSX.Element;
