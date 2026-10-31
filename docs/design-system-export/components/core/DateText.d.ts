/** Vietnamese date display: DD/MM/YYYY, DD/MM/YYYY HH:mm */
export interface DateTextProps {
  value: string | Date | null | undefined;
  mode?: 'date' | 'datetime' | 'time' | 'month' | 'relative';
  className?: string;
  style?: React.CSSProperties;
}
export declare function DateText(props: DateTextProps): JSX.Element;
