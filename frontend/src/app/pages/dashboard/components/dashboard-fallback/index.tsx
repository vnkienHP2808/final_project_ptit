import { Card, Result, Tag } from 'antd'
import { DashboardOutlined } from '@ant-design/icons'
import type { CurrentUser } from '@/shared/types/auth.type'

interface DashboardFallbackProps {
  user: CurrentUser | null
}

const DashboardFallback = ({ user }: DashboardFallbackProps) => (
  <div className='mx-auto max-w-4xl'>
    <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm'>
      <Result
        icon={<DashboardOutlined className='text-5xl text-indigo-500' />}
        title={`Xin chào ${user?.fullName || 'bạn'}`}
        subTitle='Trang tổng quan doanh thu, tồn kho và công nợ chỉ dành cho ADMIN/OWNER. Vui lòng chọn nghiệp vụ phù hợp ở menu bên trái.'
        extra={
          <div className='flex flex-col items-center gap-2'>
            <Tag color='blue'>Vai trò: {user?.roles.join(', ') || 'Chưa xác định'}</Tag>
            <span className='text-xs text-slate-400'>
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
