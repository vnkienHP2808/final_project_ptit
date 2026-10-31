export interface LimitationNoteProps {
  /** caveat = assumptions/limits · expert = needs professional review · scope = out of scope / insufficient evidence */
  kind?: 'caveat' | 'expert' | 'scope';
  title?: React.ReactNode;
  items?: React.ReactNode[];
  children?: React.ReactNode;
}
export declare function LimitationNote(props: LimitationNoteProps): JSX.Element;
