export interface AISuggestionProps {
  label?: React.ReactNode;
  children?: React.ReactNode;
  /** "Áp dụng" (opens a normal edit form, never writes silently) + "Bỏ qua" */
  actions?: React.ReactNode;
  /** Set to null to hide the unsaved marker (only when already applied) */
  unsavedLabel?: React.ReactNode | null;
}
export declare function AISuggestion(props: AISuggestionProps): JSX.Element;
