import dayjs from 'dayjs'
import { useState } from 'react'
import { Button, Combobox, NumberInput, Popover, SegmentedControl, StateView, Tag } from '@/shared/design-system'
import {
  DAY_TONE_CLASSES,
  DIRTY_RING,
  ERROR_RING,
  TODAY_RING,
  buildFieldKey,
  resolveDayTone,
  type AttendanceField,
  type AttendanceFieldErrors
} from '@/app/pages/attendances/attendance-page.util'
import {
  OT_DAILY_LIMIT_HOURS,
  OT_NON_WORKING_DAY_LIMIT_HOURS,
  WEEKDAY_SHORT_LABELS
} from '@/shared/constants/attendance.constant'
import type {
  AttendanceCell,
  AttendanceCellPatch,
  AttendanceEdit,
  AttendanceRow,
  AttendanceStatus
} from '@/shared/types/attendance.type'
import { buildCellKey, formatAttendanceNumber, resolveAttendanceCellDisplay } from '@/shared/utils/attendance.util'

interface AttendanceCalendarProps {
  monthStr: string
  rows: AttendanceRow[]
  locked: boolean
  edits: Record<string, AttendanceEdit>
  onCellChange: (row: AttendanceRow, cell: AttendanceCell, patch: AttendanceCellPatch) => void
  /** Ô số đang gõ sai (theo buildFieldKey), để tô đỏ ô ngày và hiện lại câu lỗi khi mở Popover */
  fieldErrors: AttendanceFieldErrors
  onFieldInvalid: (row: AttendanceRow, cell: AttendanceCell, field: AttendanceField, message: string | null) => void
  /** Đổi khi trang bỏ thay đổi hoặc tải lại, để ô số xóa chữ gõ dở */
  resetKey: number
}

// Loại ngày chọn trong popover: đi làm / nghỉ phép (hưởng lương) / nghỉ không phép
type AttendanceDayMode = 'WORK' | 'LEAVE' | 'ABSENT'

const MODE_OPTIONS: { value: AttendanceDayMode; label: string }[] = [
  { value: 'WORK', label: 'Đi làm' },
  { value: 'LEAVE', label: 'Nghỉ phép (hưởng lương)' },
  { value: 'ABSENT', label: 'Nghỉ không phép' }
]

// Lịch Việt Nam bắt đầu từ thứ 2: T2..T7, CN
const WEEK_HEADERS = [...WEEKDAY_SHORT_LABELS.slice(1), WEEKDAY_SHORT_LABELS[0]]

const AttendanceCalendar = ({
  monthStr,
  rows,
  locked,
  edits,
  onCellChange,
  fieldErrors,
  onFieldInvalid,
  resetKey
}: AttendanceCalendarProps) => {
  const [selectedCode, setSelectedCode] = useState<string | null>(null)
  const [openDate, setOpenDate] = useState<string | null>(null)
  const todayStr = dayjs().format('YYYY-MM-DD')

  const currentRow = rows.find((row) => row.employeeCode === selectedCode) ?? rows[0] ?? null
  if (!currentRow) {
    return <StateView kind='empty' compact description='Chưa có nhân viên nào — thêm nhân viên trước khi chấm công' />
  }

  // tra ô theo ngày thay vì theo vị trí — tránh lỗi khi bảng còn dữ liệu tháng cũ trong lúc tải tháng mới
  const cellByDate = new Map(currentRow.cells.map((cell) => [cell.date, cell]))

  const firstDay = dayjs(`${monthStr}-01`)
  const daysInMonth = firstDay.daysInMonth()
  const startOffset = (firstDay.day() + 6) % 7 // thứ 2 = 0
  const totalCells = Math.ceil((startOffset + daysInMonth) / 7) * 7

  const changeMode = (row: AttendanceRow, cell: AttendanceCell, mode: AttendanceDayMode) => {
    if (mode === 'LEAVE') {
      onCellChange(row, cell, { status: 'LEAVE', workAmount: 0, otHours: 0 })
    } else if (mode === 'ABSENT') {
      onCellChange(row, cell, { status: 'ABSENT', workAmount: 0, otHours: 0 })
    } else {
      // về "đi làm": bỏ trạng thái phép/không phép, giữ số công/OT hiện có để sửa tiếp
      onCellChange(row, cell, { status: null })
    }
  }

  const renderEditor = (
    row: AttendanceRow,
    cell: AttendanceCell,
    workAmount: number | null,
    otHours: number | null,
    status: AttendanceStatus | null
  ) => {
    const isWorkingDay = cell.dayType === 'NORMAL'
    const isWeeklyRest = cell.dayType === 'WEEKLY_REST'
    const isHolidayType = cell.dayType === 'HOLIDAY'
    const otLimit = isWorkingDay ? OT_DAILY_LIMIT_HOURS : OT_NON_WORKING_DAY_LIMIT_HOURS
    const mode: AttendanceDayMode = status === 'LEAVE' ? 'LEAVE' : status === 'ABSENT' ? 'ABSENT' : 'WORK'
    const canEditValues = !locked && mode === 'WORK'
    const cellKey = buildCellKey(row.employeeCode, cell.date)
    const workError = fieldErrors[buildFieldKey(cellKey, 'work')]?.message
    const otError = fieldErrors[buildFieldKey(cellKey, 'ot')]?.message
    const workId = `attendance-work-${cell.date}`
    const otId = `attendance-ot-${cell.date}`

    return (
      <div className='flex w-64 flex-col gap-2 p-3'>
        <div className='text-text-muted text-xs font-medium'>
          {WEEKDAY_SHORT_LABELS[dayjs(cell.date).day()]}, {dayjs(cell.date).format('DD/MM/YYYY')}
        </div>

        {isWorkingDay && (
          <div>
            <div className='text-text-muted mb-1 text-xs'>Loại ngày</div>
            {locked ? (
              <div className='text-text-body text-sm'>
                {MODE_OPTIONS.find((option) => option.value === mode)?.label}
              </div>
            ) : (
              // SegmentedControl xếp dọc, rộng hết Popover vì nhãn dài
              <div className='[&_.sb-seg]:flex [&_.sb-seg]:w-full [&_.sb-seg]:flex-col'>
                <SegmentedControl
                  ariaLabel='Loại ngày'
                  value={mode}
                  options={MODE_OPTIONS}
                  onChange={(value) => changeMode(row, cell, value as AttendanceDayMode)}
                />
              </div>
            )}
            {mode === 'LEAVE' && (
              <div className='text-status-warning-fg mt-1 text-[11px] leading-tight'>
                Nghỉ phép hưởng nguyên lương, không cần nhập công/OT.
              </div>
            )}
            {mode === 'ABSENT' && (
              <div className='text-status-danger-fg mt-1 text-[11px] leading-tight'>
                Nghỉ không phép, không hưởng lương.
              </div>
            )}
          </div>
        )}

        <div>
          <div className='flex items-center justify-between gap-2'>
            <label htmlFor={workId} className='text-text-secondary text-sm'>
              Công
            </label>
            <NumberInput
              id={workId}
              size='sm'
              className='w-24'
              decimals={2}
              min={0}
              max={1}
              value={workAmount}
              placeholder={isHolidayType && workAmount === null ? '—' : undefined}
              disabled={!canEditValues || isHolidayType}
              error={Boolean(workError)}
              resetKey={resetKey}
              onChange={(value) => onCellChange(row, cell, { workAmount: value })}
              onInvalidChange={(message) => onFieldInvalid(row, cell, 'work', message)}
            />
          </div>
          {workError && <div className='text-status-danger-fg mt-1 text-right text-xs'>{workError}</div>}
        </div>

        <div>
          <div className='flex items-center justify-between gap-2'>
            <label htmlFor={otId} className='text-text-secondary text-sm'>
              OT (tối đa {otLimit}h)
            </label>
            <NumberInput
              id={otId}
              size='sm'
              className='w-24'
              decimals={2}
              min={0}
              max={otLimit}
              value={otHours === 0 ? null : otHours}
              disabled={!canEditValues}
              error={Boolean(otError)}
              resetKey={resetKey}
              onChange={(value) => onCellChange(row, cell, { otHours: value })}
              onInvalidChange={(message) => onFieldInvalid(row, cell, 'ot', message)}
            />
          </div>
          {otError && <div className='text-status-danger-fg mt-1 text-right text-xs'>{otError}</div>}
        </div>

        {isHolidayType && (
          <div className='text-[11px] leading-tight text-cyan-700'>
            Ngày lễ hưởng nguyên lương (1 công). Có làm thêm thì nhập OT.
          </div>
        )}

        {isWeeklyRest && (
          <div className='text-status-attention-fg text-[11px] leading-tight'>
            Ngày nghỉ hằng tuần: công nhập ở đây là làm thêm — 1 công = 8 giờ tăng ca (lương x2).
          </div>
        )}

        {!locked && mode === 'WORK' && !isHolidayType && (
          <div className='flex gap-1'>
            <Button size='sm' onClick={() => onCellChange(row, cell, { workAmount: 1 })}>
              1 công
            </Button>
            <Button size='sm' onClick={() => onCellChange(row, cell, { workAmount: 0.5 })}>
              0,5
            </Button>
            <Button
              size='sm'
              variant='danger-ghost'
              disabled={workAmount === null && otHours === null}
              onClick={() => onCellChange(row, cell, { workAmount: null, otHours: null })}
            >
              Xoá
            </Button>
          </div>
        )}

        {(cell.checkIn || cell.checkOut || cell.lateMinutes > 0 || cell.earlyLeaveMinutes > 0) && (
          <div className='border-border-subtle text-text-muted flex flex-col gap-0.5 border-t pt-1 text-xs'>
            {cell.checkIn && <div>Giờ vào: {cell.checkIn}</div>}
            {cell.checkOut && <div>Giờ ra: {cell.checkOut}</div>}
            {cell.lateMinutes > 0 && <div>Đi muộn: {cell.lateMinutes} phút</div>}
            {cell.earlyLeaveMinutes > 0 && <div>Về sớm: {cell.earlyLeaveMinutes} phút</div>}
          </div>
        )}

        <Button size='sm' variant='primary' block onClick={() => setOpenDate(null)}>
          Xong
        </Button>
      </div>
    )
  }

  return (
    <div className='flex flex-col gap-3'>
      <div className='flex flex-wrap items-center gap-4'>
        <div className='w-72'>
          <Combobox<AttendanceRow>
            aria-label='Chọn nhân viên'
            value={currentRow}
            options={rows}
            getKey={(row) => row.employeeCode}
            getLabel={(row) => `${row.employeeCode} — ${row.fullName}`}
            onChange={(row) => {
              if (!row) return
              setSelectedCode(row.employeeCode)
              setOpenDate(null)
            }}
          />
        </div>
        <div className='flex flex-wrap items-center gap-2 text-sm'>
          <span className='text-text-muted'>Đã lưu:</span>
          <Tag tone='success'>Công {formatAttendanceNumber(currentRow.totalWork)}</Tag>
          <Tag tone='info'>OT {formatAttendanceNumber(currentRow.totalOt)}h</Tag>
          <Tag tone='warning'>Phép {currentRow.leaveDays}</Tag>
          <Tag tone='danger'>Không phép {currentRow.absentDays}</Tag>
        </div>
      </div>

      <div className='grid grid-cols-7 gap-1'>
        {WEEK_HEADERS.map((header) => (
          <div
            key={header}
            className='rounded-control bg-surface-subtle text-text-muted py-1 text-center text-xs font-medium'
          >
            {header}
          </div>
        ))}

        {Array.from({ length: totalCells }, (_, index) => {
          const dayNumber = index - startOffset + 1
          if (dayNumber < 1 || dayNumber > daysInMonth) {
            return (
              <div
                key={`empty-${index}`}
                className='rounded-control border-border-subtle bg-surface-subtle/40 min-h-[92px] border border-dashed'
              />
            )
          }

          const dateStr = `${monthStr}-${String(dayNumber).padStart(2, '0')}`
          const cell = cellByDate.get(dateStr)
          // bảng đang tải tháng mới — ô chưa khớp ngày thì hiện khung trống an toàn thay vì lỗi
          if (!cell) {
            return (
              <div
                key={dateStr}
                className='rounded-control border-border-default bg-surface-card flex min-h-[92px] flex-col gap-1 border p-1.5'
              >
                <span className='text-text-strong text-sm font-semibold'>{dayNumber}</span>
              </div>
            )
          }
          const key = buildCellKey(currentRow.employeeCode, cell.date)
          const edit = edits[key]
          const workAmount = edit ? edit.workAmount : cell.workAmount
          const otHours = edit ? edit.otHours : cell.otHours
          const status = edit ? edit.status : cell.status
          const display = resolveAttendanceCellDisplay(cell, workAmount, status)
          const tone = DAY_TONE_CLASSES[resolveDayTone(cell, workAmount, status)]
          const isToday = cell.date === todayStr
          const futureDate = cell.date > todayStr
          const hasError = Boolean(fieldErrors[buildFieldKey(key, 'work')] || fieldErrors[buildFieldKey(key, 'ot')])
          const ringClass = hasError ? ERROR_RING : edit ? DIRTY_RING : isToday ? TODAY_RING : ''

          return (
            <Popover
              key={cell.date}
              placement='bottom-start'
              open={!futureDate && openDate === cell.date}
              onOpenChange={(open) => setOpenDate(open && !futureDate ? cell.date : null)}
              trigger={
                <button
                  type='button'
                  aria-label={`Ngày ${dayjs(cell.date).format('DD/MM/YYYY')}`}
                  disabled={futureDate}
                  title={futureDate ? 'Chưa thể chấm công ngày tương lai' : undefined}
                  className={`rounded-control flex min-h-[92px] flex-col gap-1 border p-1.5 text-left ${tone.cell} ${ringClass} ${
                    locked || futureDate ? 'cursor-not-allowed' : 'cursor-pointer hover:shadow-md'
                  }`}
                >
                  <span className='flex w-full items-center justify-between'>
                    <span className={`text-sm font-semibold ${isToday ? 'text-blue-600' : 'text-text-strong'}`}>
                      {dayNumber}
                    </span>
                    {isToday && <span className='text-[10px] font-medium text-blue-600'>Hôm nay</span>}
                  </span>

                  <span className='flex flex-wrap items-center gap-1'>
                    {workAmount !== null && workAmount > 0 && (
                      <span
                        className={`rounded-tag px-1 text-[11px] font-medium ${
                          cell.dayType === 'WEEKLY_REST'
                            ? 'bg-orange-600/10 text-orange-700'
                            : 'bg-green-600/10 text-green-700'
                        }`}
                      >
                        {formatAttendanceNumber(workAmount)} công{cell.dayType === 'WEEKLY_REST' ? ' làm thêm' : ''}
                      </span>
                    )}
                    {otHours !== null && otHours > 0 && (
                      <span className='rounded-tag bg-blue-600/10 px-1 text-[11px] font-medium text-blue-700'>
                        OT {formatAttendanceNumber(otHours)}h
                      </span>
                    )}
                  </span>

                  {display.label && <span className={`text-[11px] leading-tight ${tone.label}`}>{display.label}</span>}
                  {futureDate && <span className='text-text-muted text-[10px]'>Chưa đến ngày</span>}
                </button>
              }
            >
              {renderEditor(currentRow, cell, workAmount, otHours, status)}
            </Popover>
          )
        })}
      </div>
    </div>
  )
}

export default AttendanceCalendar
