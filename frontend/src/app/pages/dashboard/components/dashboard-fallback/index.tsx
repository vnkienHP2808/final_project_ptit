import { Card, StateView, Tag } from '@/shared/design-system'
import type { CurrentUser } from '@/shared/types/auth.type'

interface DashboardFallbackProps {
  user: CurrentUser | null
}

const DashboardFallback = ({ user }: DashboardFallbackProps) => (
  <div className='mx-auto max-w-4xl'>
    <Card>
      <StateView
        icon='dashboard'
        title={`Xin chào ${user?.fullName || 'bạn'}`}
        description='Trang tổng quan doanh thu, tồn kho và công nợ chỉ dành cho ADMIN/OWNER. Vui lòng chọn nghiệp vụ phù hợp ở menu bên trái.'
        actions={
          <div className='flex flex-col items-center gap-2'>
            <Tag tone='info'>Vai trò: {user?.roles.join(', ') || 'Chưa xác định'}</Tag>
            <span className='text-text-muted text-xs'>
              Bạn vẫn có thể sử dụng các màn hình nghiệp vụ được phân quyền.
            </span>
          </div>
        }
      />
    </Card>
  </div>
)

export type { DashboardFallbackProps }
export default DashboardFallback
