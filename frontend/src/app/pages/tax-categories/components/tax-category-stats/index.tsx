import { Card, Flex, Typography } from 'antd'
import { CheckCircleOutlined, ClockCircleOutlined, StopOutlined, TagOutlined } from '@ant-design/icons'
import type { ReactNode } from 'react'

interface TaxCategoryStatsProps {
  total: number
  active: number
  upcoming: number
  expired: number
  isLoading: boolean
}

interface StatCardProps {
  label: string
  value: number | string
  icon: ReactNode
  iconClassName: string
  valueClassName: string
  hint: string
}

const StatCard = ({ label, value, icon, iconClassName, valueClassName, hint }: StatCardProps) => (
  <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
    <Flex align='flex-start' justify='space-between' gap={12}>
      <div className='min-w-0'>
        <Typography.Text className='text-xs font-medium tracking-wide text-slate-500 uppercase'>
          {label}
        </Typography.Text>
        <div className={`mt-1 text-2xl leading-tight font-semibold ${valueClassName}`}>{value}</div>
        <div className='mt-1 truncate text-xs text-slate-400'>{hint}</div>
      </div>
      <Flex align='center' justify='center' className={`size-10 shrink-0 rounded-xl text-lg ${iconClassName}`}>
        {icon}
      </Flex>
    </Flex>
  </Card>
)

const TaxCategoryStats = ({ total, active, upcoming, expired, isLoading }: TaxCategoryStatsProps) => {
  // Lúc mới tải, hiện khung số 0 mờ để tránh nhảy layout
  const displayValue = (value: number) => (isLoading ? '—' : value)

  return (
    <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
      <StatCard
        label='Tổng mức thuế'
        value={displayValue(total)}
        icon={<TagOutlined />}
        iconClassName='bg-indigo-50 text-indigo-600'
        valueClassName='text-slate-800'
        hint='Tất cả phiên bản đã tạo'
      />
      <StatCard
        label='Đang hiệu lực'
        value={displayValue(active)}
        icon={<CheckCircleOutlined />}
        iconClassName='bg-emerald-50 text-emerald-600'
        valueClassName='text-emerald-600'
        hint='Có thể gán cho sản phẩm'
      />
      <StatCard
        label='Sắp hiệu lực'
        value={displayValue(upcoming)}
        icon={<ClockCircleOutlined />}
        iconClassName='bg-blue-50 text-blue-600'
        valueClassName='text-blue-600'
        hint='Chưa tới ngày bắt đầu'
      />
      <StatCard
        label='Đã hết hiệu lực'
        value={displayValue(expired)}
        icon={<StopOutlined />}
        iconClassName='bg-slate-100 text-slate-500'
        valueClassName='text-slate-600'
        hint='Chỉ dùng để tra cứu'
      />
    </div>
  )
}

export default TaxCategoryStats
