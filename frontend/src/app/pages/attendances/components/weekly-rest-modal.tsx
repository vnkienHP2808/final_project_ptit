import { useEffect, useState } from 'react'
import { Button, Checkbox, Dialog } from '@/shared/design-system'
import { DAY_OF_WEEK_OPTIONS } from '@/shared/constants/attendance.constant'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import attendanceService from '@/shared/services/attendance.service'
import type { AttendanceTable, DayOfWeekCode } from '@/shared/types/attendance.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface WeeklyRestModalProps {
  open: boolean
  month: string
  weeklyRestDays: DayOfWeekCode[]
  onClose: () => void
  onSaved: (table: AttendanceTable) => void
}

const WeeklyRestModal = ({ open, month, weeklyRestDays, onClose, onSaved }: WeeklyRestModalProps) => {
  const { showSuccess, showError } = useNotificationHook()
  const [days, setDays] = useState<DayOfWeekCode[]>(weeklyRestDays)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (open) setDays(weeklyRestDays)
  }, [open, weeklyRestDays])

  // Giữ thứ tự chọn như ô chọn nhiều cũ: chọn thêm thì nối vào cuối
  const toggleDay = (code: DayOfWeekCode) =>
    setDays((prev) => (prev.includes(code) ? prev.filter((day) => day !== code) : [...prev, code]))

  const handleSave = async () => {
    if (days.length === 0) {
      showError('Vui lòng chọn ít nhất một ngày nghỉ')
      return
    }
    setSaving(true)
    try {
      const response = await attendanceService.updateWeeklyRest(month, { weeklyRestDays: days })
      onSaved(response.data.data)
      showSuccess(response.data.message)
      onClose()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog
      open={open}
      title='Cấu hình nghỉ hằng tuần'
      size='md'
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Đóng</Button>
          <Button variant='primary' loading={saving} onClick={handleSave}>
            Lưu
          </Button>
        </>
      }
    >
      <p className='text-text-muted mb-3 text-sm'>
        Chọn các thứ được nghỉ hằng tuần. Ngày nghỉ không tính công, không tính vắng.
      </p>
      <div role='group' aria-label='Chọn ngày nghỉ' className='grid grid-cols-2 gap-2 sm:grid-cols-4'>
        {DAY_OF_WEEK_OPTIONS.map((option) => (
          <Checkbox
            key={option.value}
            label={option.label}
            checked={days.includes(option.value)}
            onChange={() => toggleDay(option.value)}
          />
        ))}
      </div>
      <p className='text-text-muted mt-3 text-xs'>
        Đổi lịch nghỉ không tự tính lại ngày công chuẩn của tháng đã tạo. Sau khi lưu, bấm &quot;Tính lại&quot; ở màn
        hình chính nếu cần.
      </p>
    </Dialog>
  )
}

export default WeeklyRestModal
