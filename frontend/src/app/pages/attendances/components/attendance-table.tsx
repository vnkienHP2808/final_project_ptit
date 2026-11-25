import dayjs from 'dayjs'
import type { CSSProperties } from 'react'
import { NumberInput, StateView } from '@/shared/design-system'
import {
  DAY_TONE_CLASSES,
  DIRTY_RING,
  ERROR_RING,
  buildFieldKey,
  resolveDayTone,
  type AttendanceField,
  type AttendanceFieldErrors
} from '@/app/pages/attendances/attendance-page.util'
import {
  OT_DAILY_LIMIT_HOURS,
  OT_NON_WORKING_DAY_LIMIT_HOURS,
  WEEKDAY_CODES_BY_JS_DAY,
  WEEKDAY_SHORT_LABELS
} from '@/shared/constants/attendance.constant'
import type {
  AttendanceCell,
  AttendanceCellPatch,
  AttendanceEdit,
  AttendanceRow,
  DayOfWeekCode
} from '@/shared/types/attendance.type'
import { buildCellKey, resolveAttendanceCellDisplay } from '@/shared/utils/attendance.util'

interface AttendanceTableProps {
  monthStr: string
  daysInMonth: number
  rows: AttendanceRow[]
  locked: boolean
  edits: Record<string, AttendanceEdit>
  holidayDates: Set<string>
  weeklyRestDays: DayOfWeekCode[]
  emptyText: string
  fieldErrors: AttendanceFieldErrors
  resetKey: number
  onCellChange: (row: AttendanceRow, cell: AttendanceCell, patch: AttendanceCellPatch) => void
  onFieldInvalid: (row: AttendanceRow, cell: AttendanceCell, field: AttendanceField, message: string | null) => void
}

const EMPLOYEE_WIDTH = 160
const DAY_WIDTH = 82
// Các cột tổng dính mép phải, tính từ phải sang: right = tổng độ rộng các cột bên phải nó
const TOTAL_COLUMNS: { key: string; title: string; width: number; value: (row: AttendanceRow) => number }[] = [
  { key: 'totalWork', title: 'Tổng công', width: 84, value: (row) => row.totalWork },
  { key: 'totalOt', title: 'Tổng OT', width: 74, value: (row) => row.totalOt },
  { key: 'leaveDays', title: 'Phép', width: 64, value: (row) => row.leaveDays },
  { key: 'absentDays', title: 'Không phép', width: 88, value: (row) => row.absentDays }
]
const totalRightOffset = (index: number) =>
  TOTAL_COLUMNS.slice(index + 1).reduce((sum, column) => sum + column.width, 0)

const stickyLeft: CSSProperties = { left: 0, width: EMPLOYEE_WIDTH, minWidth: EMPLOYEE_WIDTH }

/** Bảng công cả tháng: mỗi ô có ô công và ô OT, cột nhân viên dính trái, cột tổng dính phải */
const AttendanceTable = ({
  monthStr,
  daysInMonth,
  rows,
  locked,
  edits,
  holidayDates,
  weeklyRestDays,
  emptyText,
  fieldErrors,
  resetKey,
  onCellChange,
  onFieldInvalid
}: AttendanceTableProps) => {
  const todayStr = dayjs().format('YYYY-MM-DD')
  const days = Array.from({ length: daysInMonth }, (_, index) => {
    const date = dayjs(`${monthStr}-${String(index + 1).padStart(2, '0')}`)
    const dateStr = date.format('YYYY-MM-DD')
    const isHoliday = holidayDates.has(dateStr)
    return {
      dayNumber: index + 1,
      date,
      dateStr,
      isHoliday,
      isWeeklyRest: !isHoliday && weeklyRestDays.includes(WEEKDAY_CODES_BY_JS_DAY[date.day()]),
      isToday: dateStr === todayStr
    }
  })

  const renderDayCell = (row: AttendanceRow, cell: AttendanceCell) => {
    const key = buildCellKey(row.employeeCode, cell.date)
    const edit = edits[key]
    const workAmount = edit ? edit.workAmount : cell.workAmount
    const otHours = edit ? edit.otHours : cell.otHours
    const status = edit ? edit.status : cell.status
    const display = resolveAttendanceCellDisplay(cell, workAmount, status)
    const tone = DAY_TONE_CLASSES[resolveDayTone(cell, workAmount, status)]
    const note = display.label === 'Nghỉ hằng tuần' ? '' : display.label
    const isHolidayType = cell.dayType === 'HOLIDAY'
    const otLimit = cell.dayType === 'NORMAL' ? OT_DAILY_LIMIT_HOURS : OT_NON_WORKING_DAY_LIMIT_HOURS
    const workError = fieldErrors[buildFieldKey(key, 'work')]
    const otError = fieldErrors[buildFieldKey(key, 'ot')]
    const label = `ngày ${dayjs(cell.date).format('DD/MM')} của ${row.employeeCode}`
    const futureDate = cell.date > todayStr
    const ringClass = workError || otError ? ERROR_RING : edit ? DIRTY_RING : ''

    return (
      <div className={`rounded-control flex flex-col gap-1 p-0.5 ${tone.cell} ${ringClass}`}>
        <NumberInput
          aria-label={`Công ${label}`}
          size='sm'
          className='w-full'
          decimals={2}
          min={0}
          max={1}
          placeholder={isHolidayType && workAmount === null ? '—' : 'Công'}
          value={workAmount}
          // ngày lễ luôn 1 công hưởng nguyên lương, không sửa tay
          disabled={locked || isHolidayType || futureDate}
          error={Boolean(workError)}
          resetKey={resetKey}
          onChange={(value) => onCellChange(row, cell, { workAmount: value })}
          onInvalidChange={(message) => onFieldInvalid(row, cell, 'work', message)}
        />
        <NumberInput
          aria-label={`OT ${label}`}
          size='sm'
          className='w-full'
          decimals={2}
          min={0}
          max={otLimit}
          placeholder='OT'
          value={otHours === 0 ? null : otHours}
          disabled={locked || futureDate}
          error={Boolean(otError)}
          resetKey={resetKey}
          onChange={(value) => onCellChange(row, cell, { otHours: value })}
          onInvalidChange={(message) => onFieldInvalid(row, cell, 'ot', message)}
        />
        {note && <span className={`text-center text-[10px] leading-none ${tone.label}`}>{note}</span>}
        {futureDate && <span className='text-text-muted text-center text-[10px]'>Chưa đến ngày</span>}
      </div>
    )
  }

  return (
    <div className='sb-table-wrap' style={{ maxHeight: 520 }}>
      <table className='sb-table sb-table--compact' style={{ width: 'max-content', minWidth: '100%' }}>
        <thead>
          <tr>
            <th className='sticky z-[3]' style={stickyLeft}>
              Nhân viên
            </th>
            {days.map((day) => (
              <th key={day.dateStr} className='px-1 text-center' style={{ width: DAY_WIDTH, minWidth: DAY_WIDTH }}>
                <div className='text-center leading-tight'>
                  <div
                    className={`text-[10px] font-normal ${
                      day.isHoliday ? 'text-cyan-700' : day.isWeeklyRest ? 'text-text-disabled' : 'text-text-muted'
                    }`}
                  >
                    {WEEKDAY_SHORT_LABELS[day.date.day()]}
                  </div>
                  <div
                    className={`${
                      day.isHoliday
                        ? 'font-bold text-cyan-700'
                        : day.isWeeklyRest
                          ? 'text-text-disabled font-medium'
                          : 'text-text-strong font-semibold'
                    } ${day.isToday ? 'rounded-tag mx-auto w-6 bg-blue-100 text-blue-700' : ''}`}
                  >
                    {day.dayNumber}
                  </div>
                </div>
              </th>
            ))}
            {TOTAL_COLUMNS.map((column, index) => (
              <th
                key={column.key}
                className='sticky z-[3] text-center'
                style={{ right: totalRightOffset(index), width: column.width, minWidth: column.width }}
              >
                {column.title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr>
              <td colSpan={daysInMonth + 1 + TOTAL_COLUMNS.length} className='h-auto p-0'>
                <StateView kind='empty' compact description={emptyText} />
              </td>
            </tr>
          ) : (
            rows.map((row) => (
              <tr key={row.employeeCode}>
                <td className='bg-surface-card sticky z-[2]' style={stickyLeft}>
                  <div className='text-text-strong font-medium'>{row.employeeCode}</div>
                  <div className='text-text-muted text-xs'>{row.fullName}</div>
                </td>
                {days.map((day) => {
                  const cell = row.cells.find((item) => item.date === day.dateStr)
                  return (
                    <td key={day.dateStr} className='h-auto px-1 py-1'>
                      {cell ? renderDayCell(row, cell) : null}
                    </td>
                  )
                })}
                {TOTAL_COLUMNS.map((column, index) => (
                  <td
                    key={column.key}
                    className='bg-surface-card sticky z-[2] text-center tabular-nums'
                    style={{ right: totalRightOffset(index) }}
                  >
                    {column.value(row)}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  )
}

export default AttendanceTable
