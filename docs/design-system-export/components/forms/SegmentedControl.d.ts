import type { IconName } from '../core/Icon';
export interface SegmentedOption { value: string; label: string; icon?: IconName; count?: number; }
export interface SegmentedControlProps { options: SegmentedOption[]; value: string; onChange?: (value: string) => void; ariaLabel?: string; }
export declare function SegmentedControl(props: SegmentedControlProps): JSX.Element;
