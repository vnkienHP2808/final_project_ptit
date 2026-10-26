import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router-dom'
import { App as AntdApp, ConfigProvider } from 'antd'
import viVN from 'antd/locale/vi_VN'
import { LoadingProvider } from '@/shared/context/LoadingContext'
import { AuthProvider } from '@/shared/context/AuthContext'
import GlobalLoading from '@/shared/components/loading'
import { router } from './router'
import './styles/index.css'

const appRouter = createBrowserRouter(router)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {/* Locale tiếng Việt cho các component AntD (phân trang, DatePicker...) và App để notification hiện đúng theme */}
    <ConfigProvider locale={viVN}>
      <AntdApp>
        <LoadingProvider>
          <AuthProvider>
            <GlobalLoading />
            <RouterProvider router={appRouter} />
          </AuthProvider>
        </LoadingProvider>
      </AntdApp>
    </ConfigProvider>
  </StrictMode>
)
