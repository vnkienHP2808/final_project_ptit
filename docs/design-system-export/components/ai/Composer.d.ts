import type { IconName } from '../core/Icon';
export interface ComposerProps {
  value?: string;
  onChange?: (v: string) => void;
  onSubmit?: (v: string) => void;
  placeholder?: string;
  disabled?: boolean;
  /** Waiting for an answer — disables send, shows spinner */
  busy?: boolean;
  hint?: React.ReactNode;
  /** Small controls left of the hint (attach product…) */
  tools?: React.ReactNode;
}
export declare function Composer(props: ComposerProps): JSX.Element;
export interface TypingIndicatorProps { label?: string; }
export declare function TypingIndicator(props: TypingIndicatorProps): JSX.Element;
export interface StarterPrompt { title: string; hint?: string; icon?: IconName; question?: string; }
export interface StarterPromptsProps { items: StarterPrompt[]; onPick?: (p: StarterPrompt) => void; }
export declare function StarterPrompts(props: StarterPromptsProps): JSX.Element;
