export interface RadioProps { label?: React.ReactNode; description?: React.ReactNode; checked?: boolean; disabled?: boolean; name?: string; value?: string; onChange?: (e: React.ChangeEvent<HTMLInputElement>) => void; }
export declare function Radio(props: RadioProps): JSX.Element;
