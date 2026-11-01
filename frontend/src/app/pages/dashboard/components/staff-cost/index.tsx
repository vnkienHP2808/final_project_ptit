import { useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import { Card, Money, MonthPicker, StatCard, StateView, Tag, Tooltip } from '@/shared/design-system'
import type { StaffCost } from '@/shared/types/dashboard.type'
import { formatNumber } from '@/shared/utils/number.util'
import type { DashboardResource } from '../../hooks/use-dashboard'
import { BlockError, BlockLoading } from '../block-state'

interface StaffCostCardProps {
  resource: DashboardResource<StaffCost>
  month: Dayjs
  onMonthChange: (month: Dayjs) => void
  onRetry: () => void
}

const StaffCostCard = ({ resource, month, onMonthChange, onRetry }: StaffCostCardProps) => {
  const data = resource.data
  // Ô tháng gõ sai hoặc bị xóa trống thì hiện lại tháng đang xem (như DatePicker cũ không cho xóa),
  // câu lỗi giữ lại dưới ô để người dùng biết vì sao chữ vừa gõ không được nhận
  const [monthError, setMonthError] = useState<string | null>(null)
  const [resetKey, setResetKey] = useState(0)

  const handleMonthChange = (value: Dayjs | null) => {
    if (value) {
      setMonthError(null)
      onMonthChange(value)
      return
    }
    setResetKey((key) => key + 1)
  }

  return (
    <Card
      className='h-full'
      title='Chi phí nhân sự'
      icon='team'
      actions={
        <div className='w-[132px]'>
          <MonthPicker
            aria-label='Chọn tháng xem chi phí nhân sự'
            value={month.startOf('month')}
            onChange={handleMonthChange}
            error={monthError !== null}
            resetKey={resetKey}
            // Lần reset gọi lại với null: bỏ qua để câu lỗi vừa báo không bị xóa
            onInvalidChange={(message) => {
              if (message) setMonthError(message)
            }}
          />
        </div>
      }
    >
      {monthError && (
        <div className='text-status-danger-fg mb-3 text-xs' role='alert'>
          {monthError}
        </div>
      )}

      {resource.error ? (
        <BlockError title='Không tải được chi phí nhân sự' message={resource.error} onRetry={onRetry} />
      ) : resource.isLoading && !data ? (
        <BlockLoading label='Đang tải chi phí nhân sự' lines={4} />
      ) : data ? (
        <div>
          <StatCard
            label={
              <span className='flex w-full flex-wrap items-center justify-between gap-2'>
                Tổng chi phí nhân sự
                <Tooltip
                  content={
                    data.estimated
                      ? 'Tháng chưa có bảng lương APPROVED/PAID nên backend tạm tính theo lương cơ bản và số ngày làm việc.'
                      : 'Lấy tổng lương thực nhận từ bảng lương đã duyệt hoặc đã chi.'
                  }
                >
                  <Tag
                    tone={data.estimated ? 'warning' : 'success'}
                    icon={data.estimated ? 'clock-circle' : 'check-circle'}
                    className='cursor-help'
                  >
                    {data.estimated ? 'Tạm tính' : 'Đã chốt lương'}
                  </Tag>
                </Tooltip>
              </span>
            }
            value={<Money value={Number(data.totalCost)} compact />}
            footer={
              <div className='mt-2 grid grid-cols-2 gap-3 text-xs'>
                <div>
                  <div className='text-text-muted'>Nhân viên trong tháng</div>
                  <div className='text-text-body sb-num mt-0.5 text-sm font-medium'>
                    {formatNumber(Number(data.employeeCount))}
                  </div>
                </div>
                <div>
                  <div className='text-text-muted'>Tháng</div>
                  <div className='text-text-body sb-num mt-0.5 text-sm font-medium'>
                    {dayjs(`${data.month}-01`).format('MM/YYYY')}
                  </div>
                </div>
              </div>
            }
          />

          <div className='text-text-muted mt-3 text-xs leading-relaxed'>
            {data.estimated
              ? 'Tháng chưa chốt lương nên số liệu đang tạm tính theo lương cơ bản. Vào Bảng lương để tính và duyệt số chính thức.'
              : 'Số liệu lấy từ bảng lương đã duyệt/đã chi của tháng.'}
          </div>
        </div>
      ) : (
        <StateView compact kind='empty' title='Chưa có dữ liệu chi phí nhân sự' />
      )}
    </Card>
  )
}

export type { StaffCostCardProps }
export default StaffCostCard
