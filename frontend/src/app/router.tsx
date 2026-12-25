import type { RouteObject } from 'react-router-dom'
import ProtectedRoute from '@/shared/components/protected-routes'
import RouteError from '@/shared/components/route-error'
import {
  ADMIN_USER_ROLES,
  ATTENDANCE_ROLES,
  BANK_TRANSACTION_ROLES,
  COMPANY_ROLES,
  CUSTOMER_ROLES,
  EMPLOYEE_ROLES,
  INVOICE_ROLES,
  PRODUCT_READ_ROLES,
  PURCHASE_ORDER_READ_ROLES,
  PAYROLL_ROLES,
  SALARY_RULE_ROLES,
  STOCKTAKE_ROLES,
  SUPPLIER_READ_ROLES,
  TAX_ALERT_ROLES,
  TAX_CATEGORY_ROLES
} from '@/shared/constants/menu.constant'
import MainLayout from './layout/main'

// /login và /403 trang công khai; các trang còn lại qua ProtectedRoute rồi vào MainLayout (header đăng xuất + footer)
const pages: RouteObject[] = [
  { path: '/gioi-thieu', lazy: () => import('./pages/hero').then((m) => ({ Component: m.default })) },
  { path: '/login', lazy: () => import('./pages/login').then((m) => ({ Component: m.default })) },
  {
    path: '/',
    element: (
      <ProtectedRoute>
        <MainLayout />
      </ProtectedRoute>
    ),
    children: [
      {
        // lỗi mở một trang trong khung chính: thanh bên và đầu trang vẫn còn
        errorElement: <RouteError />,
        children: [
          { index: true, lazy: () => import('./pages/dashboard').then((m) => ({ Component: m.default })) },
          // Trợ lý thuế: mọi vai trò đã đăng nhập (nhóm quyền chat của AI là *)
          { path: 'assistant', lazy: () => import('./pages/assistant').then((m) => ({ Component: m.default })) },
          // Kho luật: mọi vai trò xem; nút ghi chỉ hiện với người duyệt (quyền thật do proxy Java chặn)
          { path: 'legal', lazy: () => import('./pages/legal').then((m) => ({ Component: m.default })) },
          {
            path: 'legal/read/:documentId?',
            lazy: () => import('./pages/legal-reader').then((m) => ({ Component: m.default }))
          },
          {
            // Route chặn theo vai trò, trang con vẫn lazy-load bình thường
            element: <ProtectedRoute roles={COMPANY_ROLES} />,
            children: [
              { path: 'company', lazy: () => import('./pages/company').then((m) => ({ Component: m.default })) }
            ]
          },
          {
            element: <ProtectedRoute roles={CUSTOMER_ROLES} />,
            children: [
              {
                path: 'customers',
                lazy: () => import('./pages/customers').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={SUPPLIER_READ_ROLES} />,
            children: [
              {
                path: 'suppliers',
                lazy: () => import('./pages/suppliers').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={PRODUCT_READ_ROLES} />,
            children: [
              {
                path: 'products',
                lazy: () => import('./pages/products').then((m) => ({ Component: m.default }))
              },
              {
                path: 'products/:id',
                lazy: () => import('./pages/products/detail').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={INVOICE_ROLES} />,
            children: [
              {
                path: 'invoices',
                lazy: () => import('./pages/invoices').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={STOCKTAKE_ROLES} />,
            children: [
              {
                path: 'stocktakes',
                lazy: () => import('./pages/stocktakes').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={BANK_TRANSACTION_ROLES} />,
            children: [
              {
                path: 'bank-transactions',
                lazy: () => import('./pages/bank-transactions').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={PURCHASE_ORDER_READ_ROLES} />,
            children: [
              {
                path: 'purchase-orders',
                lazy: () => import('./pages/purchase-orders').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={TAX_CATEGORY_ROLES} />,
            children: [
              {
                path: 'tax-categories',
                lazy: () => import('./pages/tax-categories').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            // Cảnh báo thuế suất (Luồng 2): kế toán và chủ doanh nghiệp xử lý cảnh báo, chạy quét
            element: <ProtectedRoute roles={TAX_ALERT_ROLES} />,
            children: [
              {
                path: 'tax-alerts',
                lazy: () => import('./pages/tax-alerts').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={SALARY_RULE_ROLES} />,
            children: [
              {
                path: 'salary-rules',
                lazy: () => import('./pages/salary-rules').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={PAYROLL_ROLES} />,
            children: [
              {
                path: 'payrolls',
                lazy: () => import('./pages/payrolls').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={EMPLOYEE_ROLES} />,
            children: [
              {
                path: 'employees',
                lazy: () => import('./pages/employees').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={ATTENDANCE_ROLES} />,
            children: [
              {
                path: 'attendances',
                lazy: () => import('./pages/attendances').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute />,
            children: [
              {
                path: 'leave-requests',
                lazy: () => import('./pages/leave-requests').then((m) => ({ Component: m.default }))
              }
            ]
          },
          {
            element: <ProtectedRoute roles={ADMIN_USER_ROLES} />,
            children: [
              {
                path: 'admin/users',
                lazy: () => import('./pages/admin-users').then((m) => ({ Component: m.default }))
              }
            ]
          }
        ]
      }
    ]
  },
  { path: '403', lazy: () => import('./pages/forbidden').then((m) => ({ Component: m.default })) },
  { path: '*', lazy: () => import('./pages/not-found').then((m) => ({ Component: m.default })) }
]

// Trang lỗi ở gốc cho trang công khai (giới thiệu, đăng nhập) và lỗi ngoài khung chính
const router: RouteObject[] = [{ errorElement: <RouteError />, children: pages }]

export { router }
