import { Alert, Button, Card, DatePicker, Empty, Flex, Skeleton, Tag, Tooltip } from 'antd'
import { CheckCircleOutlined, ClockCircleOutlined, TeamOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import type { StaffCost } from '@/shared/types/dashboard.type'
import { formatCurrency, formatNumber } from '@/shared/utils/number.util'
import type { DashboardResource } from '../../hooks/use-dashboard'

interface StaffCostCardProps {
  resource: DashboardResource<StaffCost>
  month: Dayjs
  onMonthChange: (month: Dayjs) => void
  onRetry: () => void
}

const StaffCostCard = ({ resource, month, onMonthChange, onRetry }: StaffCostCardProps) => {
  const data = resource.data

  return (
    <Card
      className='!h-full !rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={10}>
          <span className='flex size-8 items-center justify-center rounded-lg bg-violet-50 text-violet-600'>
            <TeamOutlined />
          </span>
          <span>Chi phí nhân sự</span>
        </Flex>
      }
      extra={
        <DatePicker
          picker='month'
          size='small'
          value={month}
          format='MM/YYYY'
          allowClear={false}
          onChange={(value) => value && onMonthChange(value)}
          className='w-[120px]'
          aria-label='Chọn tháng xem chi phí nhân sự'
        />
      }
    >
      {resource.error ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được chi phí nhân sự'
          description={resource.error}
          action={
            <Button size='small' onClick={onRetry}>
              Thử lại
            </Button>
          }
        />
      ) : resource.isLoading && !data ? (
        <Skeleton active paragraph={{ rows: 4 }} />
      ) : data ? (
        <div>
          <div className='rounded-xl border border-violet-100 bg-gradient-to-br from-violet-50 to-white p-4'>
            <Flex align='center' justify='space-between' gap={8} wrap='wrap'>
              <span className='text-xs font-medium text-violet-700'>Tổng chi phí nhân sự</span>
              <Tooltip
                title={
                  data.estimated
                    ? 'Tháng chưa có bảng lương APPROVED/PAID nên backend tạm tính theo lương cơ bản và số ngày làm việc.'
                    : 'Lấy tổng lương thực nhận từ bảng lương đã duyệt hoặc đã chi.'
                }
              >
                <Tag
                  color={data.estimated ? 'gold' : 'green'}
                  icon={data.estimated ? <ClockCircleOutlined /> : <CheckCircleOutlined />}
                  className='!mr-0 !cursor-help'
                >
                  {data.estimated ? 'Tạm tính' : 'Đã chốt lương'}
                </Tag>
              </Tooltip>
            </Flex>
            <div className='mt-1 text-2xl font-semibold text-violet-700'>{formatCurrency(Number(data.totalCost))}</div>

            <div className='mt-3 grid grid-cols-2 gap-3 text-xs'>
              <div>
                <div className='text-slate-400'>Nhân viên trong tháng</div>
                <div className='mt-0.5 text-sm font-medium text-slate-700'>
                  {formatNumber(Number(data.employeeCount))}
                </div>
              </div>
              <div>
                <div className='text-slate-400'>Tháng</div>
                <div className='mt-0.5 text-sm font-medium text-slate-700'>
                  {dayjs(`${data.month}-01`).format('MM/YYYY')}
                </div>
              </div>
            </div>
          </div>

          <div className='mt-3 text-xs leading-relaxed text-slate-500'>
            {data.estimated
              ? 'Tháng chưa chốt lương nên số liệu đang tạm tính theo lương cơ bản. Vào Bảng lương để tính và duyệt số chính thức.'
              : 'Số liệu lấy từ bảng lương đã duyệt/đã chi của tháng.'}
          </div>
        </div>
      ) : (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description='Chưa có dữ liệu chi phí nhân sự' />
      )}
    </Card>
  )
}

export type { StaffCostCardProps }
export default StaffCostCard
