import type { IconName } from '../core/icon-map'

export type FeedbackTone = 'success' | 'warning' | 'danger' | 'info' | 'neutral'

export const TONE_ICON: Record<FeedbackTone, IconName> = {
  success: 'check-circle',
  warning: 'warning',
  danger: 'close-circle',
  info: 'info-circle',
  neutral: 'info-circle'
}

export const TONE_COLOR: Record<FeedbackTone, string> = {
  success: 'var(--status-success-solid)',
  warning: 'var(--amber-600)',
  danger: 'var(--status-danger-solid)',
  info: 'var(--status-info-solid)',
  neutral: 'var(--slate-500)'
}
