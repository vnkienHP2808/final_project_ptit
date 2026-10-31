/**
 * Label + control + hint/error wrapper. Errors are Vietnamese and sit directly under the control.
 * @startingPoint section="Forms" subtitle="Labelled inputs, selects, checkboxes and switches" viewport="700x420"
 */
export interface FieldProps {
  label?: React.ReactNode;
  required?: boolean;
  hint?: React.ReactNode;
  /** Replaces hint when present */
  error?: React.ReactNode;
  htmlFor?: string;
  className?: string;
  style?: React.CSSProperties;
  children: React.ReactNode;
}
export declare function Field(props: FieldProps): JSX.Element;
