import { Button, DatePicker, Input, Modal, Tag } from 'antd'
import dayjs, { type Dayjs } from 'dayjs'
import { useEffect, useState } from 'react'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import attendanceService from '@/shared/services/attendance.service'
import type { AttendanceHoliday, AttendanceTable } from '@/shared/types/attendance.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface HolidayModalProps {
  open: boolean
  month: string
  holidays: AttendanceHoliday[]
  onClose: () => void
  onSaved: (table: AttendanceTable) => void
}

const HolidayModal = ({ open, month, holidays, onClose, onSaved }: HolidayModalProps) => {
  const { showSuccess, showError } = useNotificationHook()
  const [draft, setDraft] = useState<AttendanceHoliday[]>(holidays)
  const [suggestions, setSuggestions] = useState<AttendanceHoliday[]>([])
  const [loadingSuggestions, setLoadingSuggestions] = useState(false)
  const [saving, setSaving] = useState(false)
  const monthStart = dayjs(`${month}-01`)

  useEffect(() => {
    if (!open) return
    setDraft(holidays)
    const loadSuggestions = async () => {
      setLoadingSuggestions(true)
      try {
        const response = await attendanceService.getHolidaySuggestions(month)
        setSuggestions(response.data.data)
      } catch (error) {
        showError(getErrorMessage(error))
      } finally {
        setLoadingSuggestions(false)
      }
    }
    void loadSuggestions()
  }, [open, month, holidays, showError])

  const updateHoliday = (index: number, patch: Partial<AttendanceHoliday>) => {
    setDraft((prev) => prev.map((item, i) => (i === index ? { ...item, ...patch } : item)))
  }

  const removeHoliday = (index: number) => {
    setDraft((prev) => prev.filter((_, i) => i !== index))
  }

  const addHoliday = () => {
    setDraft((prev) => [...prev, { date: monthStart.format('YYYY-MM-DD'), name: '' }])
  }

  const addSuggestion = (suggestion: AttendanceHoliday) => {
    setDraft((prev) => [...prev, suggestion])
  }

  const isPicked = (date: string) => draft.some((item) => item.date === date)

  const disableOutsideMonth = (current: Dayjs) =>
    current.year() !== monthStart.year() || current.month() !== monthStart.month()

  const handleSave = async () => {
    const cleaned = draft.map((item) => ({ date: item.date, name: item.name.trim() }))
    if (cleaned.some((item) => !item.name)) {
      showError('Vui lòng nhập tên cho tất cả ngày lễ')
      return
    }
    const uniqueDates = new Set(cleaned.map((item) => item.date))
    if (uniqueDates.size !== cleaned.length) {
      showError('Có ngày lễ bị trùng, vui lòng kiểm tra lại')
      return
    }
    setSaving(true)
    try {
      const response = await attendanceService.updateHolidays({ month, holidays: cleaned })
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
      title={`Ngày lễ tháng ${month}`}
      open={open}
      onCancel={onClose}
      onOk={handleSave}
      okText='Lưu'
      cancelText='Đóng'
      confirmLoading={saving}
      width={680}
    >
      <div className='max-h-56 overflow-y-auto pr-1'>
        {draft.length === 0 && <p className='py-2 text-center text-sm text-slate-400'>Tháng này chưa có ngày lễ nào</p>}
        {draft.map((holiday, index) => (
          <div key={`${holiday.date}-${index}`} className='mb-2 flex items-center gap-2'>
            <DatePicker
              value={dayjs(holiday.date)}
              format='DD/MM/YYYY'
              allowClear={false}
              disabledDate={disableOutsideMonth}
              onChange={(date) => date && updateHoliday(index, { date: date.format('YYYY-MM-DD') })}
            />
            <Input
              value={holiday.name}
              placeholder='Tên ngày lễ'
              maxLength={100}
              onChange={(event) => updateHoliday(index, { name: event.target.value })}
            />
            <Button danger type='text' onClick={() => removeHoliday(index)}>
              Xoá
            </Button>
          </div>
        ))}
      </div>

      <Button block type='dashed' className='mt-1' onClick={addHoliday}>
        + Thêm ngày lễ
      </Button>

      <div className='mt-4 border-t border-slate-200 pt-3'>
        <div className='mb-1 flex items-center justify-between'>
          <span className='text-sm font-medium text-slate-700'>Gợi ý ngày lễ theo lịch Việt Nam</span>
          {loadingSuggestions && <span className='text-xs text-slate-400'>Đang tải...</span>}
        </div>
        <p className='mb-2 text-xs leading-relaxed text-slate-400'>
          Ngày lễ hưởng lương theo Điều 112 BLLĐ 2019 (Tết Dương lịch, Tết Nguyên đán, Giỗ Tổ Hùng Vương, 30/4, 1/5,
          Quốc khánh). Gợi ý chỉ hiện cho tháng đang xem.
        </p>
        {!loadingSuggestions && suggestions.length === 0 && (
          <p className='text-xs text-slate-500'>
            Tháng {monthStart.format('MM/YYYY')} không có ngày lễ theo quy định — thử xem các tháng có lễ (Tết Nguyên
            đán, Giỗ Tổ, 30/4–1/5, Quốc khánh) hoặc tự thêm ngày lễ riêng của công ty bằng nút bên trên.
          </p>
        )}
        {suggestions.map((suggestion) => (
          <div
            key={suggestion.date}
            className='mb-1 flex items-center justify-between rounded border border-slate-200 px-2 py-1'
          >
            <span className='text-sm text-slate-700'>
              {dayjs(suggestion.date).format('DD/MM/YYYY')} — {suggestion.name}
            </span>
            {isPicked(suggestion.date) ? (
              <Tag color='green'>Đã chọn</Tag>
            ) : (
              <Button type='link' size='small' onClick={() => addSuggestion(suggestion)}>
                Thêm
              </Button>
            )}
          </div>
        ))}
      </div>
    </Modal>
  )
}

export default HolidayModal
