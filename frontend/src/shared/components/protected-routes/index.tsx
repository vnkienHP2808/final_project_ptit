import { Navigate, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import type { RoleCode } from '@/shared/types/auth.type'
import useAuthenHook from '@/shared/hook/useAuthenHook'

interface ProtectedRouteProps {
  children: ReactNode
  roles?: RoleCode[]
}

/**
 * Bọc ngoài trang cần đăng nhập mới cho vào, dùng trong router:
 *   { index: true, element: <ProtectedRoute><Home /></ProtectedRoute> }
 * roles?: chặn thêm theo vai trò, ví dụ roles={['ADMIN', 'OWNER']}
 */
const ProtectedRoute = ({ children, roles }: ProtectedRouteProps) => {
  const { user } = useAuthenHook()
  const location = useLocation()

  // Chuyển trang phải qua <Navigate />, không gọi navigate() trong lúc render
  if (!user) return <Navigate to='/login' replace state={{ from: location }} />
  if (roles && !roles.some((role) => user.roles.includes(role))) return <Navigate to='/403' replace />

  return <>{children}</>
}
export default ProtectedRoute
