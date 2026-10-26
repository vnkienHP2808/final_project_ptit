import { Button, Empty, InputNumber, Popover, Segmented, Select } from 'antd'
import dayjs from 'dayjs'
import { useState } from 'react'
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
}

// Loại ngày chọn trong popover: đi làm / nghỉ phép (hưởng lương) / nghỉ không phép
type AttendanceDayMode = 'WORK' | 'LEAVE' | 'ABSENT'

// Lịch Việt Nam bắt đầu từ thứ 2: T2..T7, CN
const WEEK_HEADERS = [...WEEKDAY_SHORT_LABELS.slice(1), WEEKDAY_SHORT_LABELS[0]]

const AttendanceCalendar = ({ monthStr, rows, locked, edits, onCellChange }: AttendanceCalendarProps) => {
  const [selectedCode, setSelectedCode] = useState<string | null>(null)
  const [openDate, setOpenDate] = useState<string | null>(null)
  const todayStr = dayjs().format('YYYY-MM-DD')

  const currentRow = rows.find((row) => row.employeeCode === selectedCode) ?? rows[0] ?? null
  if (!currentRow) {
    return <Empty description='Chưa có nhân viên nào — thêm nhân viên trước khi chấm công' />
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

    return (
      <div className='w-52 space-y-2'>
        <div className='text-xs font-medium text-slate-500'>
          {WEEKDAY_SHORT_LABELS[dayjs(cell.date).day()]}, {dayjs(cell.date).format('DD/MM/YYYY')}
        </div>

        {isWorkingDay && (
          <div>
            <div className='mb-1 text-xs text-slate-500'>Loại ngày</div>
            <Segmented
              vertical
              block
              size='small'
              value={mode}
              disabled={locked}
              options={[
                { label: 'Đi làm', value: 'WORK' },
                { label: 'Nghỉ phép (hưởng lương)', value: 'LEAVE' },
                { label: 'Nghỉ không phép', value: 'ABSENT' }
              ]}
              onChange={(value) => changeMode(row, cell, value as AttendanceDayMode)}
            />
            {mode === 'LEAVE' && (
              <div className='mt-1 text-[11px] leading-tight text-amber-700'>
                Nghỉ phép hưởng nguyên lương, không cần nhập công/OT.
              </div>
            )}
            {mode === 'ABSENT' && (
              <div className='mt-1 text-[11px] leading-tight text-rose-700'>Nghỉ không phép, không hưởng lương.</div>
            )}
          </div>
        )}

        <div className='flex items-center justify-between gap-2'>
          <span className='text-sm text-slate-600'>Công</span>
          <InputNumber
            size='small'
            className='w-24'
            min={0}
            max={1}
            step={0.5}
            value={workAmount}
            placeholder={isHolidayType && workAmount === null ? '—' : undefined}
            disabled={!canEditValues || isHolidayType}
            onChange={(value) => onCellChange(row, cell, { workAmount: value })}
          />
        </div>

        <div className='flex items-center justify-between gap-2'>
          <span className='text-sm text-slate-600'>OT (tối đa {otLimit}h)</span>
          <InputNumber
            size='small'
            className='w-24'
            min={0}
            max={otLimit}
            step={0.5}
            value={otHours === 0 ? null : otHours}
            disabled={!canEditValues}
            onChange={(value) => onCellChange(row, cell, { otHours: value })}
          />
        </div>

        {isHolidayType && (
          <div className='text-[11px] leading-tight text-violet-700'>
            Ngày lễ hưởng nguyên lương (1 công). Có làm thêm thì nhập OT.
          </div>
        )}

        {isWeeklyRest && (
          <div className='text-[11px] leading-tight text-orange-600'>
            Ngày nghỉ hằng tuần: công nhập ở đây là làm thêm — 1 công = 8 giờ tăng ca (lương x2).
          </div>
        )}

        {!locked && mode === 'WORK' && !isHolidayType && (
          <div className='flex gap-1'>
            <Button size='small' onClick={() => onCellChange(row, cell, { workAmount: 1 })}>
              1 công
            </Button>
            <Button size='small' onClick={() => onCellChange(row, cell, { workAmount: 0.5 })}>
              0,5
            </Button>
            <Button
              size='small'
              danger
              disabled={workAmount === null && otHours === null}
              onClick={() => onCellChange(row, cell, { workAmount: null, otHours: null })}
            >
              Xoá
            </Button>
          </div>
        )}

        {(cell.checkIn || cell.checkOut || cell.lateMinutes > 0 || cell.earlyLeaveMinutes > 0) && (
          <div className='space-y-0.5 border-t border-slate-100 pt-1 text-xs text-slate-500'>
            {cell.checkIn && <div>Giờ vào: {cell.checkIn}</div>}
            {cell.checkOut && <div>Giờ ra: {cell.checkOut}</div>}
            {cell.lateMinutes > 0 && <div>Đi muộn: {cell.lateMinutes} phút</div>}
            {cell.earlyLeaveMinutes > 0 && <div>Về sớm: {cell.earlyLeaveMinutes} phút</div>}
          </div>
        )}

        <Button size='small' type='primary' block onClick={() => setOpenDate(null)}>
          Xong
        </Button>
      </div>
    )
  }

  return (
    <div className='space-y-3'>
      <div className='flex flex-wrap items-center gap-4'>
        <Select
          showSearch
          optionFilterProp='label'
          className='w-72'
          value={currentRow.employeeCode}
          onChange={(code) => {
            setSelectedCode(code)
            setOpenDate(null)
          }}
          options={rows.map((row) => ({ value: row.employeeCode, label: `${row.employeeCode} — ${row.fullName}` }))}
        />
        <div className='flex flex-wrap items-center gap-2 text-sm'>
          <span className='text-slate-500'>Đã lưu:</span>
          <span className='rounded bg-emerald-50 px-2 py-0.5 text-emerald-700'>
            Công {formatAttendanceNumber(currentRow.totalWork)}
          </span>
          <span className='rounded bg-blue-50 px-2 py-0.5 text-blue-700'>
            OT {formatAttendanceNumber(currentRow.totalOt)}h
          </span>
          <span className='rounded bg-amber-50 px-2 py-0.5 text-amber-700'>Phép {currentRow.leaveDays}</span>
          <span className='rounded bg-rose-50 px-2 py-0.5 text-rose-700'>Không phép {currentRow.absentDays}</span>
        </div>
      </div>

      <div className='grid grid-cols-7 gap-1'>
        {WEEK_HEADERS.map((header) => (
          <div key={header} className='rounded bg-slate-50 py-1 text-center text-xs font-medium text-slate-500'>
            {header}
          </div>
        ))}

        {Array.from({ length: totalCells }, (_, index) => {
          const dayNumber = index - startOffset + 1
          if (dayNumber < 1 || dayNumber > daysInMonth) {
            return (
              <div
                key={`empty-${index}`}
                className='min-h-[92px] rounded-lg border border-dashed border-slate-100 bg-slate-50/40'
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
                className='flex min-h-[92px] flex-col gap-1 rounded-lg border border-slate-200 bg-white p-1.5'
              >
                <span className='text-sm font-semibold text-slate-700'>{dayNumber}</span>
              </div>
            )
          }
          const key = buildCellKey(currentRow.employeeCode, cell.date)
          const edit = edits[key]
          const workAmount = edit ? edit.workAmount : cell.workAmount
          const otHours = edit ? edit.otHours : cell.otHours
          const status = edit ? edit.status : cell.status
          const display = resolveAttendanceCellDisplay(cell, workAmount, status)
          const isToday = cell.date === todayStr
          const ringClass = edit ? 'ring-2 ring-amber-400' : isToday ? 'ring-2 ring-blue-300' : ''

          return (
            <Popover
              key={cell.date}
              trigger='click'
              placement='bottomLeft'
              open={openDate === cell.date}
              onOpenChange={(open) => setOpenDate(open ? cell.date : null)}
              content={renderEditor(currentRow, cell, workAmount, otHours, status)}
            >
              <div
                className={`flex min-h-[92px] flex-col gap-1 rounded-lg border p-1.5 ${display.bgClass} ${display.borderClass} ${ringClass} ${
                  locked ? 'cursor-not-allowed' : 'cursor-pointer hover:shadow-md'
                }`}
              >
                <div className='flex items-center justify-between'>
                  <span className={`text-sm font-semibold ${isToday ? 'text-blue-600' : 'text-slate-700'}`}>
                    {dayNumber}
                  </span>
                  {isToday && <span className='text-[10px] font-medium text-blue-600'>Hôm nay</span>}
                </div>

                <div className='flex flex-wrap items-center gap-1'>
                  {workAmount !== null && workAmount > 0 && (
                    <span
                      className={`rounded px-1 text-[11px] font-medium ${
                        cell.dayType === 'WEEKLY_REST'
                          ? 'bg-orange-600/10 text-orange-700'
                          : 'bg-emerald-600/10 text-emerald-700'
                      }`}
                    >
                      {formatAttendanceNumber(workAmount)} công{cell.dayType === 'WEEKLY_REST' ? ' làm thêm' : ''}
                    </span>
                  )}
                  {otHours !== null && otHours > 0 && (
                    <span className='rounded bg-blue-600/10 px-1 text-[11px] font-medium text-blue-700'>
                      OT {formatAttendanceNumber(otHours)}h
                    </span>
                  )}
                </div>

                {display.label && (
                  <span className={`text-[11px] leading-tight ${display.labelClass}`}>{display.label}</span>
                )}
              </div>
            </Popover>
          )
        })}
      </div>
    </div>
  )
}

export default AttendanceCalendar
