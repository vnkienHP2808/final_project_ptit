export interface SidePanelProps {
  open?: boolean;
  /** Small label above title, e.g. "Nguồn trích dẫn" or "Giao dịch #BT-2041" */
  eyebrow?: React.ReactNode;
  title: React.ReactNode;
  actions?: React.ReactNode;
  footer?: React.ReactNode;
  onClose?: () => void;
  width?: number | string;
  /** Render in normal flow (inside a flex layout) instead of fixed to the viewport */
  inline?: boolean;
  /** Dim the page behind */
  overlay?: boolean;
  children?: React.ReactNode;
}
export declare function SidePanel(props: SidePanelProps): JSX.Element | null;
