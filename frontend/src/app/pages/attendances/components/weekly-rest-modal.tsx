import { Modal, Select } from 'antd'
import { useEffect, useState } from 'react'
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
    <Modal
      title='Cấu hình nghỉ hằng tuần'
      open={open}
      onCancel={onClose}
      onOk={handleSave}
      okText='Lưu'
      cancelText='Đóng'
      confirmLoading={saving}
    >
      <p className='mb-2 text-sm text-slate-500'>
        Chọn các thứ được nghỉ hằng tuần. Ngày nghỉ không tính công, không tính vắng.
      </p>
      <Select
        mode='multiple'
        className='w-full'
        placeholder='Chọn ngày nghỉ'
        value={days}
        onChange={(values) => setDays(values)}
        options={DAY_OF_WEEK_OPTIONS}
      />
      <p className='mt-3 text-xs text-slate-400'>
        Đổi lịch nghỉ không tự tính lại ngày công chuẩn của tháng đã tạo. Sau khi lưu, bấm &quot;Tính lại&quot; ở màn
        hình chính nếu cần.
      </p>
    </Modal>
  )
}

export default WeeklyRestModal
