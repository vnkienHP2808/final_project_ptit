import { DatePicker, Flex, Tag, Typography } from 'antd'
import { CalculatorOutlined } from '@ant-design/icons'
import type { Dayjs } from 'dayjs'
import dayjs from 'dayjs'
import { PAYROLL_STAGE_META, type PayrollStage } from '../../payroll.util'

interface PayrollHeaderProps {
  month: Dayjs
  stage: PayrollStage
  onMonthChange: (month: Dayjs) => void
}

const PayrollHeader = ({ month, stage, onMonthChange }: PayrollHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-violet-500 to-indigo-400 text-2xl text-white shadow-lg shadow-violet-200'
      >
        <CalculatorOutlined />
      </Flex>
      <div className='min-w-0'>
        <Flex align='center' gap={8} wrap='wrap'>
          <Typography.Title level={3} className='!mb-0'>
            Bảng lương
          </Typography.Title>
          <Tag color={PAYROLL_STAGE_META[stage].color} className='!mr-0'>
            {PAYROLL_STAGE_META[stage].label}
          </Tag>
        </Flex>
        <Typography.Text className='text-sm text-slate-500'>
          Tính lương theo chấm công, bảo hiểm và thuế TNCN; duyệt rồi mới chi lương.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap='wrap'>
      <span className='text-sm text-slate-500'>Kỳ lương</span>
      <DatePicker
        picker='month'
        allowClear={false}
        value={month}
        format='MM/YYYY'
        onChange={(value) => value && onMonthChange(value)}
        disabledDate={(current) => current.isAfter(dayjs(), 'month')}
        aria-label='Chọn kỳ lương'
      />
    </Flex>
  </div>
)

export default PayrollHeader
