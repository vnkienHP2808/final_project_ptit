import { Card, Flex, Typography } from 'antd'
import { CheckCircleOutlined, ClockCircleOutlined, StopOutlined, UnorderedListOutlined } from '@ant-design/icons'
import type { ReactNode } from 'react'

interface SalaryRuleStatsProps {
  total: number
  active: number
  upcoming: number
  expired: number
  isLoading: boolean
}

interface StatCardProps {
  label: string
  value: number | string
  hint: string
  icon: ReactNode
  iconClassName: string
  valueClassName: string
}

const StatCard = ({ label, value, hint, icon, iconClassName, valueClassName }: StatCardProps) => (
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

const SalaryRuleStats = ({ total, active, upcoming, expired, isLoading }: SalaryRuleStatsProps) => {
  const displayValue = (value: number) => (isLoading ? '—' : value)

  return (
    <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
      <StatCard
        label='Tổng quy tắc'
        value={displayValue(total)}
        hint='Toàn bộ tham số đã cấu hình'
        icon={<UnorderedListOutlined />}
        iconClassName='bg-indigo-50 text-indigo-600'
        valueClassName='text-slate-800'
      />
      <StatCard
        label='Đang hiệu lực'
        value={displayValue(active)}
        hint='Được dùng khi tính lương'
        icon={<CheckCircleOutlined />}
        iconClassName='bg-emerald-50 text-emerald-600'
        valueClassName='text-emerald-600'
      />
      <StatCard
        label='Sắp hiệu lực'
        value={displayValue(upcoming)}
        hint='Bắt đầu có hiệu lực trong tương lai'
        icon={<ClockCircleOutlined />}
        iconClassName='bg-blue-50 text-blue-600'
        valueClassName='text-blue-600'
      />
      <StatCard
        label='Đã hết hiệu lực'
        value={displayValue(expired)}
        hint='Chỉ còn giá trị tra cứu lịch sử'
        icon={<StopOutlined />}
        iconClassName='bg-slate-100 text-slate-500'
        valueClassName='text-slate-600'
      />
    </div>
  )
}

export default SalaryRuleStats
