import type { RouteObject } from 'react-router-dom'
import ProtectedRoute from '@/shared/components/protected-routes'
import { COMPANY_ROLES } from '@/shared/constants/menu.constant'
import MainLayout from './layout/main'

// /login và /403 trang công khai; các trang còn lại qua ProtectedRoute rồi vào MainLayout (header đăng xuất + footer)
const router: RouteObject[] = [
  { path: '/login', lazy: () => import('./pages/login').then((m) => ({ Component: m.default })) },
  {
    path: '/',
    element: (
      <ProtectedRoute>
        <MainLayout />
      </ProtectedRoute>
    ),
    children: [
      { index: true, lazy: () => import('./pages/home').then((m) => ({ Component: m.default })) },
      {
        // Route chặn theo vai trò, trang con vẫn lazy-load bình thường
        element: <ProtectedRoute roles={COMPANY_ROLES} />,
        children: [{ path: 'company', lazy: () => import('./pages/company').then((m) => ({ Component: m.default })) }]
      }
    ]
  },
  { path: '403', lazy: () => import('./pages/forbidden').then((m) => ({ Component: m.default })) },
  { path: '*', lazy: () => import('./pages/not-found').then((m) => ({ Component: m.default })) }
]

export { router }
