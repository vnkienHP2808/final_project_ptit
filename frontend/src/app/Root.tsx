import { createBrowserRouter, RouterProvider } from 'react-router-dom'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import { LoadingProvider } from '@/shared/context/LoadingContext'
import { AuthProvider } from '@/shared/context/AuthContext'
import GlobalLoading from '@/shared/components/loading'
import useThemeMode from '@/shared/hook/useThemeMode'
import { router } from './router'

const appRouter = createBrowserRouter(router)

const Root = () => {
  // Gọi sớm để đặt data-theme trên <html> ngay lần render đầu
  useThemeMode()
  return (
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
  )
}

export default Root
