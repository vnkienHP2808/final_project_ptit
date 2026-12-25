import { useCallback, useRef, useState, type ReactNode } from 'react'
import { Button } from '../core/Button'
import { Dialog } from '../feedback/Dialog'
import { ConfirmContext, type ConfirmOptions } from './confirm-context'

const TONE_ICON = { info: 'info-circle', warning: 'warning', danger: 'exclamation-circle' } as const

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [options, setOptions] = useState<ConfirmOptions | null>(null)
  const resolver = useRef<((ok: boolean) => void) | null>(null)

  const confirm = useCallback((opts: ConfirmOptions) => {
    // Hộp cũ còn mở (gọi chồng) thì coi như bị hủy
    resolver.current?.(false)
    setOptions(opts)
    return new Promise<boolean>((resolve) => {
      resolver.current = resolve
    })
  }, [])

  const settle = (ok: boolean) => {
    resolver.current?.(ok)
    resolver.current = null
    setOptions(null)
  }

  const tone = options?.tone ?? 'info'
  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      {options && (
        <Dialog
          open
          size='sm'
          title={options.title}
          description={options.description}
          tone={tone}
          icon={TONE_ICON[tone]}
          onClose={() => settle(false)}
          footer={
            <>
              {/* Hộp xóa/hủy: focus sẵn ở "Hủy" để Enter không vô tình xác nhận việc không hoàn tác được */}
              <Button variant='secondary' onClick={() => settle(false)} data-autofocus={tone === 'danger' || undefined}>
                {options.cancelText ?? 'Hủy'}
              </Button>
              <Button
                variant={tone === 'danger' ? 'danger' : 'primary'}
                onClick={() => settle(true)}
                data-autofocus={tone !== 'danger' || undefined}
              >
                {options.confirmText ?? 'Xác nhận'}
              </Button>
            </>
          }
        />
      )}
    </ConfirmContext.Provider>
  )
}
