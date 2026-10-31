import { useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import { Field, MonthPicker, PageHeader, Tag } from '@/shared/design-system'
import { PAYROLL_STAGE_META, type PayrollStage } from '../../payroll.util'

interface PayrollHeaderProps {
  month: Dayjs
  stage: PayrollStage
  onMonthChange: (month: Dayjs) => void
}

const PayrollHeader = ({ month, stage, onMonthChange }: PayrollHeaderProps) => {
  // Ô tháng gõ sai, ngoài khoảng hoặc bị xóa trống thì hiện lại kỳ đang xem (như DatePicker cũ không cho xóa),
  // câu lỗi giữ lại dưới ô để người dùng biết vì sao chữ vừa gõ không được nhận
  const [monthError, setMonthError] = useState<string | null>(null)
  const [resetKey, setResetKey] = useState(0)

  const handleChange = (value: Dayjs | null) => {
    if (value) {
      setMonthError(null)
      onMonthChange(value)
      return
    }
    setResetKey((key) => key + 1)
  }

  return (
    <PageHeader
      title='Bảng lương'
      meta={<Tag tone={PAYROLL_STAGE_META[stage].tone}>{PAYROLL_STAGE_META[stage].label}</Tag>}
      description='Tính lương theo chấm công, bảo hiểm và thuế TNCN; duyệt rồi mới chi lương.'
      actions={
        <Field label='Kỳ lương' htmlFor='payroll-month' error={monthError} className='w-48'>
          <MonthPicker
            id='payroll-month'
            aria-label='Chọn kỳ lương'
            value={month.startOf('month')}
            onChange={handleChange}
            maxMonth={dayjs()}
            resetKey={resetKey}
            // Lần reset gọi lại với null: bỏ qua để câu lỗi vừa báo không bị xóa
            onInvalidChange={(message) => {
              if (message) setMonthError(message)
            }}
          />
        </Field>
      }
    />
  )
}

export default PayrollHeader
