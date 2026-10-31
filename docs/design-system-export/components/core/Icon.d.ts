export type IconName = 'account-book' | 'appstore' | 'arrow-right' | 'arrow-up' | 'audit' | 'bank' | 'bar-chart' | 'barcode' | 'bell' | 'book' | 'bulb' | 'calculator' | 'calendar' | 'check' | 'check-circle' | 'clock-circle' | 'close' | 'close-circle' | 'column-height' | 'comment' | 'compress' | 'contacts' | 'container' | 'copy' | 'credit-card' | 'dashboard' | 'delete' | 'dollar' | 'down' | 'download' | 'edit' | 'ellipsis' | 'exclamation-circle' | 'expand' | 'export' | 'eye' | 'fall' | 'file-done' | 'file-excel' | 'file-search' | 'file-text' | 'filter' | 'fund' | 'global' | 'history' | 'home' | 'idcard' | 'inbox' | 'info-circle' | 'key' | 'left' | 'line-chart' | 'link' | 'loading' | 'lock' | 'logout' | 'menu-fold' | 'menu-unfold' | 'message' | 'minus-circle' | 'more' | 'paper-clip' | 'percentage' | 'picture' | 'pie-chart' | 'plus' | 'plus-circle' | 'printer' | 'qrcode' | 'question-circle' | 'read' | 'reload' | 'right' | 'rise' | 'robot' | 'safety' | 'scan' | 'search' | 'send' | 'setting' | 'shop' | 'shopping' | 'shopping-cart' | 'solution' | 'sort-ascending' | 'star' | 'stop' | 'swap' | 'sync' | 'tags' | 'team' | 'transaction' | 'undo' | 'unordered-list' | 'up' | 'upload' | 'user' | 'wallet' | 'warning';
/** Ant Design Outlined glyph, rendered inline with currentColor. */
export interface IconProps {
  /** Glyph name in kebab-case, e.g. 'shopping-cart' */
  name: IconName;
  /** CSS size; defaults to 1em so it follows font-size */
  size?: number | string;
  /** Accessible label; omit for decorative icons */
  title?: string;
  className?: string;
  style?: React.CSSProperties;
}
export declare function Icon(props: IconProps): JSX.Element | null;
