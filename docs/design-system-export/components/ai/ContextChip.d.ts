export interface ContextChipProps {
  kind?: 'product' | 'business' | 'period' | 'invoice' | 'supplier' | 'general';
  /** Overrides default eyebrow ("Đang hỏi về sản phẩm") */
  eyebrow?: React.ReactNode;
  title: React.ReactNode;
  /** SKU · VAT · category, or business type · tax method */
  meta?: React.ReactNode;
  imageSrc?: string;
  /** Pill form for message metadata and history rows */
  compact?: boolean;
  onRemove?: () => void;
  onChange?: () => void;
}
export declare function ContextChip(props: ContextChipProps): JSX.Element;
