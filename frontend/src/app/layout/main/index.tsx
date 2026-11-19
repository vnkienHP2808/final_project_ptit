import { useCallback, useEffect, useMemo, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import Header from '@/app/layout/header'
import Sidebar from '@/app/layout/sidebar'
import AssistantSidePanel from '@/app/layout/assistant-panel'
import {
  AssistantPanelContext,
  type AssistantPanelApi,
  type InjectedProducts
} from '@/app/layout/assistant-panel/assistant-panel.context'
import { DetailCrumbContext, DetailCrumbSetterContext } from '@/app/layout/detail-crumb.context'
import type { ContextProduct } from '@/app/pages/assistant/assistant.type'
import { newSessionId } from '@/app/pages/assistant/assistant.util'

const ASSISTANT_PATH = '/assistant'

// Khung trang cần đăng nhập theo design system: sidebar tối bên trái, thanh trên cùng và vùng nội dung cuộn dọc.
// Panel Trợ lý luôn mounted; trên desktop nằm cạnh nội dung, không che bản ghi đang xem.
const MainLayout = () => {
  const { pathname } = useLocation()
  const onAssistantPage = pathname === ASSISTANT_PATH
  const [panelOpen, setPanelOpen] = useState(false)
  // Phiên của panel giữ nguyên khi đóng/mở lại; chỉ đổi sau khi chuyển hội thoại sang trang Trợ lý
  const [panelSession, setPanelSession] = useState(newSessionId)
  // Sản phẩm trang chi tiết gửi sang panel ("Hỏi trợ lý về sản phẩm này")
  const [injected, setInjected] = useState<InjectedProducts>({ items: [], key: 0 })
  const [detailLabel, setDetailLabel] = useState<string | undefined>(undefined)

  useEffect(() => {
    if (onAssistantPage) setPanelOpen(false)
  }, [onAssistantPage])

  const close = useCallback(() => setPanelOpen(false), [])
  const expanded = useCallback(() => {
    setPanelOpen(false)
    setPanelSession(newSessionId())
  }, [])
  const openWith = useCallback((items: ContextProduct[]) => {
    setInjected((prev) => ({ items, key: prev.key + 1 }))
    setPanelOpen(true)
  }, [])
  const openWithDraft = useCallback((draft: string) => {
    setInjected((prev) => ({ items: [], key: prev.key + 1, draft }))
    setPanelOpen(true)
  }, [])
  const api = useMemo<AssistantPanelApi>(
    () => ({
      open: panelOpen && !onAssistantPage,
      toggle: () => setPanelOpen((o) => !o),
      close,
      openWith,
      openWithDraft
    }),
    [panelOpen, onAssistantPage, close, openWith, openWithDraft]
  )

  return (
    <AssistantPanelContext.Provider value={api}>
      <DetailCrumbSetterContext.Provider value={setDetailLabel}>
        <DetailCrumbContext.Provider value={detailLabel}>
          <div className='bg-surface-app flex h-dvh overflow-hidden'>
            <Sidebar />
            <div className='flex min-w-0 flex-1 flex-col'>
              <Header />
              <div className='flex min-h-0 flex-1'>
                {onAssistantPage ? (
                  // Trang Trợ lý tự chia cột và tự cuộn từng cột, không dùng lề và bề rộng tối đa của trang thường
                  <main className='min-h-0 min-w-0 flex-1 overflow-hidden'>
                    <Outlet />
                  </main>
                ) : (
                  <main className='app-page-scroll min-h-0 min-w-0 flex-1 overflow-y-auto p-6'>
                    <div className='app-page-content w-full min-w-0'>
                      <Outlet />
                    </div>
                  </main>
                )}
                <AssistantSidePanel
                  open={api.open}
                  sessionId={panelSession}
                  injectedProducts={injected}
                  onClose={close}
                  onExpanded={expanded}
                />
              </div>
            </div>
          </div>
        </DetailCrumbContext.Provider>
      </DetailCrumbSetterContext.Provider>
    </AssistantPanelContext.Provider>
  )
}

export default MainLayout
