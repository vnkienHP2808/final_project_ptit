import dayjs from 'dayjs'
import { useEffect, useRef, useState } from 'react'
import { Button, DatePicker, Dialog, Input, Tag } from '@/shared/design-system'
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

// Dòng nháp có id riêng để giữ đúng lỗi ngày của từng dòng khi thêm/xóa dòng
interface HolidayDraft extends AttendanceHoliday {
  id: number
}

const MISSING_DATE_MESSAGE = 'Vui lòng chọn ngày lễ'

const HolidayModal = ({ open, month, holidays, onClose, onSaved }: HolidayModalProps) => {
  const { showSuccess, showError } = useNotificationHook()
  const nextId = useRef(0)
  const toDraft = (holiday: AttendanceHoliday): HolidayDraft => ({ ...holiday, id: ++nextId.current })
  const [draft, setDraft] = useState<HolidayDraft[]>(() => holidays.map(toDraft))
  // Ô ngày gõ sai, ngoài tháng hoặc bị xóa trống: giữ ngày cũ trong nháp nhưng chặn lưu
  const [dateErrors, setDateErrors] = useState<Record<number, string>>({})
  const [suggestions, setSuggestions] = useState<AttendanceHoliday[]>([])
  const [loadingSuggestions, setLoadingSuggestions] = useState(false)
  const [saving, setSaving] = useState(false)
  const monthStart = dayjs(`${month}-01`)
  const monthEnd = monthStart.endOf('month').startOf('day')
  const hasDateError = Object.keys(dateErrors).length > 0

  useEffect(() => {
    if (!open) return
    setDraft(holidays.map((holiday) => ({ ...holiday, id: ++nextId.current })))
    setDateErrors({})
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

  const setDateError = (id: number, message: string | null) =>
    setDateErrors((prev) => {
      if (message === null) {
        if (!(id in prev)) return prev
        const next = { ...prev }
        delete next[id]
        return next
      }
      return { ...prev, [id]: message }
    })

  const updateHoliday = (id: number, patch: Partial<AttendanceHoliday>) => {
    setDraft((prev) => prev.map((item) => (item.id === id ? { ...item, ...patch } : item)))
  }

  const removeHoliday = (id: number) => {
    setDraft((prev) => prev.filter((item) => item.id !== id))
    setDateError(id, null)
  }

  const addHoliday = () => {
    setDraft((prev) => [...prev, toDraft({ date: monthStart.format('YYYY-MM-DD'), name: '' })])
  }

  const addSuggestion = (suggestion: AttendanceHoliday) => {
    setDraft((prev) => [...prev, toDraft(suggestion)])
  }

  const isPicked = (date: string) => draft.some((item) => item.date === date)

  const handleSave = async () => {
    if (hasDateError) return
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
    <Dialog
      open={open}
      title={`Ngày lễ tháng ${month}`}
      size='lg'
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Đóng</Button>
          <Button variant='primary' loading={saving} disabled={hasDateError} onClick={handleSave}>
            Lưu
          </Button>
        </>
      }
    >
      <div className='flex max-h-56 flex-col gap-2 overflow-y-auto pr-1'>
        {draft.length === 0 && (
          <p className='text-text-muted py-2 text-center text-sm'>Tháng này chưa có ngày lễ nào</p>
        )}
        {draft.map((holiday, index) => (
          <div key={holiday.id}>
            <div className='flex items-center gap-2'>
              <div className='w-44 shrink-0'>
                <DatePicker
                  aria-label={`Ngày lễ ${index + 1}`}
                  value={dayjs(holiday.date)}
                  minDate={monthStart}
                  maxDate={monthEnd}
                  error={Boolean(dateErrors[holiday.id])}
                  onChange={(date) => {
                    if (date) {
                      updateHoliday(holiday.id, { date: date.format('YYYY-MM-DD') })
                      setDateError(holiday.id, null)
                    } else {
                      setDateError(holiday.id, MISSING_DATE_MESSAGE)
                    }
                  }}
                  // Câu lỗi cụ thể (gõ sai, ngoài tháng) báo sau onChange(null); null thì bỏ qua để giữ lỗi ô trống
                  onInvalidChange={(message) => {
                    if (message) setDateError(holiday.id, message)
                  }}
                />
              </div>
              <Input
                className='flex-1'
                aria-label={`Tên ngày lễ ${index + 1}`}
                value={holiday.name}
                placeholder='Tên ngày lễ'
                maxLength={100}
                onChange={(event) => updateHoliday(holiday.id, { name: event.target.value })}
              />
              <Button
                variant='danger-ghost'
                aria-label={`Xóa ngày lễ ${index + 1}`}
                onClick={() => removeHoliday(holiday.id)}
              >
                Xoá
              </Button>
            </div>
            {dateErrors[holiday.id] && <p className='text-status-danger-fg mt-1 text-xs'>{dateErrors[holiday.id]}</p>}
          </div>
        ))}
      </div>

      <Button block className='mt-2 border-dashed' onClick={addHoliday}>
        + Thêm ngày lễ
      </Button>

      <div className='border-border-subtle mt-4 border-t pt-3'>
        <div className='mb-1 flex items-center justify-between'>
          <span className='text-text-strong text-sm font-medium'>Gợi ý ngày lễ theo lịch Việt Nam</span>
          {loadingSuggestions && <span className='text-text-muted text-xs'>Đang tải...</span>}
        </div>
        <p className='text-text-muted mb-2 text-xs leading-relaxed'>
          Ngày lễ hưởng lương theo Điều 112 BLLĐ 2019 (Tết Dương lịch, Tết Nguyên đán, Giỗ Tổ Hùng Vương, 30/4, 1/5,
          Quốc khánh). Gợi ý chỉ hiện cho tháng đang xem.
        </p>
        {!loadingSuggestions && suggestions.length === 0 && (
          <p className='text-text-secondary text-xs'>
            Tháng {monthStart.format('MM/YYYY')} không có ngày lễ theo quy định — thử xem các tháng có lễ (Tết Nguyên
            đán, Giỗ Tổ, 30/4–1/5, Quốc khánh) hoặc tự thêm ngày lễ riêng của công ty bằng nút bên trên.
          </p>
        )}
        <div className='flex flex-col gap-1'>
          {suggestions.map((suggestion) => (
            <div
              key={suggestion.date}
              className='rounded-control border-border-default flex items-center justify-between border px-2 py-1'
            >
              <span className='text-text-body text-sm'>
                {dayjs(suggestion.date).format('DD/MM/YYYY')} — {suggestion.name}
              </span>
              {isPicked(suggestion.date) ? (
                <Tag tone='success'>Đã chọn</Tag>
              ) : (
                <Button variant='link' size='sm' onClick={() => addSuggestion(suggestion)}>
                  Thêm
                </Button>
              )}
            </div>
          ))}
        </div>
      </div>
    </Dialog>
  )
}

export default HolidayModal
