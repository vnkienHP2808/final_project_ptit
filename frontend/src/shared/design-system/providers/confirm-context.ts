import { createContext, useContext, type ReactNode } from 'react'

export interface ConfirmOptions {
  title: ReactNode
  description?: ReactNode
  confirmText?: string
  cancelText?: string
  tone?: 'info' | 'warning' | 'danger'
}

export type ConfirmFn = (options: ConfirmOptions) => Promise<boolean>

export const ConfirmContext = createContext<ConfirmFn | null>(null)

/** Hỏi xác nhận: trả true khi bấm nút xác nhận, false khi Hủy, Esc hoặc bấm ra ngoài */
export function useConfirm(): ConfirmFn {
  const confirm = useContext(ConfirmContext)
  if (!confirm) throw new Error('useConfirm phải dùng bên trong <ConfirmProvider>')
  return confirm
}
