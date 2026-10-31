import { createBrowserRouter, RouterProvider } from 'react-router-dom'
import { StyleProvider } from '@ant-design/cssinjs'
import { App as AntdApp, ConfigProvider, theme } from 'antd'
import viVN from 'antd/locale/vi_VN'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import { LoadingProvider } from '@/shared/context/LoadingContext'
import { AuthProvider } from '@/shared/context/AuthContext'
import GlobalLoading from '@/shared/components/loading'
import useThemeMode from '@/shared/hook/useThemeMode'
import { router } from './router'

const appRouter = createBrowserRouter(router)

// Các trang chưa chuyển khỏi Ant Design dùng theme khớp token design system (màu chính, font, bo góc)
// để đứng chung khung mới không bị lệch tông; gỡ cùng Ant Design ở đợt cuối.
const Root = () => {
  const { mode } = useThemeMode()
  return (
    // CSS của Ant Design vào layer riêng (antd) để class Tailwind và design system ghi đè được
    <StyleProvider layer>
      <ConfigProvider
        locale={viVN}
        theme={{
          algorithm: mode === 'dark' ? theme.darkAlgorithm : theme.defaultAlgorithm,
          token: {
            colorPrimary: '#2456E0',
            fontFamily: "'Be Vietnam Pro', system-ui, sans-serif",
            borderRadius: 6,
            // Nền và màu chữ sáng chỉ đặt ở theme sáng; theme tối để thuật toán dark của Ant Design tự tính
            ...(mode === 'dark' ? {} : { colorBgLayout: '#F4F6FA', colorText: '#1E293B' })
          }
        }}
      >
        <AntdApp>
          <ToastProvider>
            <ConfirmProvider>
              <LoadingProvider>
                <AuthProvider>
                  <GlobalLoading />
                  <RouterProvider router={appRouter} />
                </AuthProvider>
              </LoadingProvider>
            </ConfirmProvider>
          </ToastProvider>
        </AntdApp>
      </ConfigProvider>
    </StyleProvider>
  )
}

export default Root
