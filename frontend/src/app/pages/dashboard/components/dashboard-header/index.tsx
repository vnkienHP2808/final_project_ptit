import dayjs from 'dayjs'
import { Button, PageHeader, Tag, Tooltip } from '@/shared/design-system'

interface DashboardHeaderProps {
  fullName: string
  isRefreshing: boolean
  onRefresh: () => void
}

const DashboardHeader = ({ fullName, isRefreshing, onRefresh }: DashboardHeaderProps) => (
  <PageHeader
    title='Tổng quan doanh nghiệp'
    description={
      <>
        Xin chào <span className='text-text-strong font-medium'>{fullName}</span> · {dayjs().format('DD/MM/YYYY')}
      </>
    }
    actions={
      <>
        <Tooltip content='Số liệu dashboard được cache 10 phút. Bấm làm mới để xóa cache và tải lại từ cơ sở dữ liệu.'>
          <Tag icon='info-circle' className='cursor-help'>
            Cache 10 phút
          </Tag>
        </Tooltip>
        <Button variant='primary' icon='reload' loading={isRefreshing} onClick={onRefresh}>
          Làm mới dữ liệu
        </Button>
      </>
    }
  />
)

export type { DashboardHeaderProps }
export default DashboardHeader
