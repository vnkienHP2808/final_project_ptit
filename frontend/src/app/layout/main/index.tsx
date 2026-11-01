import { useCallback, useEffect, useMemo, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import Header from '@/app/layout/header'
import Sidebar from '@/app/layout/sidebar'
import AssistantSidePanel from '@/app/layout/assistant-panel'
import { AssistantPanelContext, type AssistantPanelApi } from '@/app/layout/assistant-panel/assistant-panel.context'
import { newSessionId } from '@/app/pages/assistant/assistant.util'

const ASSISTANT_PATH = '/assistant'

// Khung trang cần đăng nhập theo design system: sidebar tối bên trái, thanh trên cùng và vùng nội dung cuộn dọc.
// Panel Trợ lý (mở từ TopBar) luôn mounted, đóng thì chỉ ẩn. Từ 1600 px nằm cạnh nội dung; hẹp hơn thì nổi đè lên.
const MainLayout = () => {
  const { pathname } = useLocation()
  const onAssistantPage = pathname === ASSISTANT_PATH
  const [panelOpen, setPanelOpen] = useState(false)
  // Phiên của panel giữ nguyên khi đóng/mở lại; chỉ đổi sau khi chuyển hội thoại sang trang Trợ lý
  const [panelSession, setPanelSession] = useState(newSessionId)

  useEffect(() => {
    if (onAssistantPage) setPanelOpen(false)
  }, [onAssistantPage])

  const close = useCallback(() => setPanelOpen(false), [])
  const expanded = useCallback(() => {
    setPanelOpen(false)
    setPanelSession(newSessionId())
  }, [])
  const api = useMemo<AssistantPanelApi>(
    () => ({ open: panelOpen && !onAssistantPage, toggle: () => setPanelOpen((o) => !o), close }),
    [panelOpen, onAssistantPage, close]
  )

  return (
    <AssistantPanelContext.Provider value={api}>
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
              <main className='min-h-0 min-w-0 flex-1 overflow-y-auto p-6'>
                <div className='mx-auto max-w-[var(--layout-content-max)]'>
                  <Outlet />
                </div>
              </main>
            )}
            <AssistantSidePanel open={api.open} sessionId={panelSession} onClose={close} onExpanded={expanded} />
          </div>
        </div>
      </div>
    </AssistantPanelContext.Provider>
  )
}

export default MainLayout
