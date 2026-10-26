import {
  Alert,
  Button,
  Card,
  DatePicker,
  Flex,
  Input,
  InputNumber,
  Segmented,
  Space,
  Spin,
  Table,
  Tag,
  Tooltip,
  Typography
} from 'antd'
import type { TableColumnsType } from 'antd'
import {
  CalendarOutlined,
  ClockCircleOutlined,
  LeftOutlined,
  ReloadOutlined,
  RightOutlined,
  SettingOutlined,
  TeamOutlined,
  UploadOutlined
} from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import { useEffect, useMemo, useState } from 'react'
import AttendanceCalendar from '@/app/pages/attendances/components/attendance-calendar'
import HolidayModal from '@/app/pages/attendances/components/holiday-modal'
import ImportModal from '@/app/pages/attendances/components/import-modal'
import WeeklyRestModal from '@/app/pages/attendances/components/weekly-rest-modal'
import {
  OT_DAILY_LIMIT_HOURS,
  OT_NON_WORKING_DAY_LIMIT_HOURS,
  WEEKDAY_CODES_BY_JS_DAY,
  WEEKDAY_SHORT_LABELS,
  dayOfWeekLabel
} from '@/shared/constants/attendance.constant'
import useLoadingHook from '@/shared/hook/useLoadingHook'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import attendanceService from '@/shared/services/attendance.service'
import type {
  AttendanceCell,
  AttendanceCellPatch,
  AttendanceEdit,
  AttendanceHoliday,
  AttendanceRow,
  AttendanceTable,
  AttendanceUpsertItem,
  DayOfWeekCode
} from '@/shared/types/attendance.type'
import {
  ATTENDANCE_LEGEND,
  buildCellKey,
  formatAttendanceNumber,
  normalizeSearchText,
  resolveAttendanceCellDisplay
} from '@/shared/utils/attendance.util'
import { getErrorMessage } from '@/shared/utils/error.util'

type AttendanceView = 'calendar' | 'table'

// Hằng số dùng chung để tránh tạo mảng mới mỗi lần render
const EMPTY_WEEKLY_REST_DAYS: DayOfWeekCode[] = []
const EMPTY_HOLIDAYS: AttendanceHoliday[] = []
const EMPTY_ROWS: AttendanceRow[] = []

const AttendancePage = () => {
  const { showSuccess, showError } = useNotificationHook()
  const { start, finish } = useLoadingHook()
  const [view, setView] = useState<AttendanceView>('calendar')
  const [month, setMonth] = useState<Dayjs>(dayjs())
  const [table, setTable] = useState<AttendanceTable | null>(null)
  const [edits, setEdits] = useState<Record<string, AttendanceEdit>>({})
  const [loading, setLoading] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [standardDaysDraft, setStandardDaysDraft] = useState<number | null>(null)
  const [weeklyRestOpen, setWeeklyRestOpen] = useState(false)
  const [holidayOpen, setHolidayOpen] = useState(false)
  const [importOpen, setImportOpen] = useState(false)
  const [keyword, setKeyword] = useState('')
  const [holidaySuggestions, setHolidaySuggestions] = useState<AttendanceHoliday[]>([])

  const monthStr = month.format('YYYY-MM')
  const locked = table?.locked ?? false
  const dirtyCount = Object.keys(edits).length

  // Lọc nhanh theo mã/tên không phân biệt dấu để tra cứu khi nhân viên khiếu nại
  const normalizedKeyword = normalizeSearchText(keyword)
  const allRows = table?.rows ?? EMPTY_ROWS
  const visibleRows = normalizedKeyword
    ? allRows.filter((row) => normalizeSearchText(`${row.employeeCode} ${row.fullName}`).includes(normalizedKeyword))
    : allRows

  const stats = useMemo(() => {
    const rows = table?.rows ?? EMPTY_ROWS
    return {
      employees: rows.length,
      totalWork: rows.reduce((sum, row) => sum + row.totalWork, 0),
      totalOt: rows.reduce((sum, row) => sum + row.totalOt, 0)
    }
  }, [table])

  useEffect(() => {
    let ignore = false
    const load = async () => {
      setLoading(true)
      try {
        const response = await attendanceService.getTable(monthStr)
        if (ignore) return
        setTable(response.data.data)
        setEdits({})
        setStandardDaysDraft(response.data.data.standardDays)
      } catch (error) {
        if (ignore) return
        setTable(null)
        showError(getErrorMessage(error))
      } finally {
        if (!ignore) setLoading(false)
      }
    }
    void load()
    return () => {
      ignore = true
    }
  }, [monthStr, reloadKey, showError])

  // Gợi ý ngày lễ của tháng đang xem (đếm nhắc trên thanh công cụ để không bỏ sót lễ)
  useEffect(() => {
    let ignore = false
    attendanceService
      .getHolidaySuggestions(monthStr)
      .then((response) => {
        if (!ignore) setHolidaySuggestions(response.data.data ?? [])
      })
      .catch(() => {
        if (!ignore) setHolidaySuggestions([])
      })
    return () => {
      ignore = true
    }
  }, [monthStr, reloadKey])

  const applyTable = (nextTable: AttendanceTable) => {
    setTable(nextTable)
    setStandardDaysDraft(nextTable.standardDays)
    setEdits({})
  }

  const shiftMonth = (offset: number) => setMonth((current) => current.add(offset, 'month'))

  const handleCellChange = (row: AttendanceRow, cell: AttendanceCell, patch: AttendanceCellPatch) => {
    setEdits((prev) => {
      const key = buildCellKey(row.employeeCode, cell.date)
      const current = prev[key] ?? {
        employeeCode: row.employeeCode,
        workDate: cell.date,
        workAmount: cell.workAmount,
        otHours: cell.otHours,
        status: cell.status
      }
      const next = { ...current, ...patch }
      // Ngày thường: nhập OT mà ô công còn trống thì hiểu là 1 công (khớp quy tắc backend) và hiện luôn để không bị "âm thầm".
      // Ngày nghỉ tuần/lễ chỉ nhập OT nghĩa là làm thêm, không tự thêm công.
      if (cell.dayType === 'NORMAL' && patch.otHours != null && patch.otHours > 0 && next.workAmount === null) {
        next.workAmount = 1
      }
      return { ...prev, [key]: next }
    })
  }

  const handleSaveManual = async () => {
    // Tra cứu nhanh ô chấm công theo nhân viên + ngày để biết loại ngày (thường/nghỉ tuần/lễ)
    const cellByKey = new Map<string, AttendanceCell>()
    for (const row of allRows) {
      for (const cell of row.cells) {
        cellByKey.set(buildCellKey(row.employeeCode, cell.date), cell)
      }
    }

    const items: AttendanceUpsertItem[] = []
    for (const edit of Object.values(edits)) {
      const dayType = cellByKey.get(buildCellKey(edit.employeeCode, edit.workDate))?.dayType ?? 'NORMAL'

      // Ô bị xoá trắng: ngày thường là nghỉ không phép (0 công); ngày nghỉ tuần/lễ backend xoá bản ghi.
      // Riêng ngày phép thì giữ trạng thái phép (bản ghi từ đơn nghỉ đã duyệt) — không tính thành vắng.
      if (edit.workAmount === null && edit.otHours === null) {
        items.push({
          employeeCode: edit.employeeCode,
          workDate: edit.workDate,
          workAmount: 0,
          otHours: 0,
          status: edit.status === 'LEAVE' ? 'LEAVE' : null
        })
        continue
      }

      items.push({
        employeeCode: edit.employeeCode,
        workDate: edit.workDate,
        // Ngày nghỉ/lễ mà chỉ nhập OT: gửi 0 công thay vì để backend hiểu ngầm thành 1 công
        workAmount: edit.workAmount === null && dayType !== 'NORMAL' ? 0 : edit.workAmount,
        otHours: edit.otHours,
        // Giữ nguyên ngày phép/không phép/ngày lễ đã đánh dấu, các trường hợp khác để backend tự suy từ số công
        status: edit.status === 'LEAVE' || edit.status === 'ABSENT' || edit.status === 'HOLIDAY' ? edit.status : null
      })
    }

    if (items.length === 0) {
      setEdits({})
      showError('Chưa có thay đổi nào để lưu')
      return
    }

    start()
    try {
      const response = await attendanceService.saveManual({ month: monthStr, items })
      applyTable(response.data.data)
      showSuccess(response.data.message)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      finish()
    }
  }

  const handleSaveStandardDays = async () => {
    if (standardDaysDraft === null || standardDaysDraft < 1 || standardDaysDraft > 31) {
      showError('Ngày công chuẩn phải trong khoảng 1..31')
      return
    }
    start()
    try {
      const response = await attendanceService.updateStandardDays({ month: monthStr, standardDays: standardDaysDraft })
      applyTable(response.data.data)
      showSuccess(response.data.message)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      finish()
    }
  }

  const handleRecalculateStandardDays = async () => {
    start()
    try {
      const response = await attendanceService.updateStandardDays({ month: monthStr, standardDays: null })
      applyTable(response.data.data)
      showSuccess(response.data.message)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      finish()
    }
  }

  const todayStr = dayjs().format('YYYY-MM-DD')
  const daysInMonth = table?.daysInMonth ?? 0
  const monthlyHolidayDates = useMemo(
    () => new Set((table?.holidays ?? EMPTY_HOLIDAYS).map((holiday) => holiday.date)),
    [table]
  )
  const weeklyRestDays = table?.weeklyRestDays ?? EMPTY_WEEKLY_REST_DAYS
  const pendingHolidaySuggestions = holidaySuggestions.filter((suggestion) => !monthlyHolidayDates.has(suggestion.date))

  const renderDayCell = (row: AttendanceRow, cell: AttendanceCell) => {
    const key = buildCellKey(row.employeeCode, cell.date)
    const edit = edits[key]
    const workAmount = edit ? edit.workAmount : cell.workAmount
    const otHours = edit ? edit.otHours : cell.otHours
    const status = edit ? edit.status : cell.status
    const display = resolveAttendanceCellDisplay(cell, workAmount, status)
    const note = display.label === 'Nghỉ hằng tuần' ? '' : display.label
    const isHolidayType = cell.dayType === 'HOLIDAY'
    const otLimit = cell.dayType === 'NORMAL' ? OT_DAILY_LIMIT_HOURS : OT_NON_WORKING_DAY_LIMIT_HOURS

    return (
      <div className={`flex flex-col gap-1 rounded p-0.5 ${display.bgClass} ${edit ? 'ring-1 ring-amber-400' : ''}`}>
        <InputNumber
          size='small'
          min={0}
          max={1}
          step={0.5}
          controls={false}
          placeholder={isHolidayType && workAmount === null ? '—' : 'Công'}
          value={workAmount}
          // ngày lễ luôn 1 công hưởng nguyên lương, không sửa tay
          disabled={locked || isHolidayType}
          className='w-full'
          onChange={(value) => handleCellChange(row, cell, { workAmount: value })}
        />
        <InputNumber
          size='small'
          min={0}
          max={otLimit}
          step={0.5}
          controls={false}
          placeholder='OT'
          value={otHours === 0 ? null : otHours}
          disabled={locked}
          className='w-full'
          onChange={(value) => handleCellChange(row, cell, { otHours: value })}
        />
        {note && <span className={`text-center text-[10px] leading-none ${display.labelClass}`}>{note}</span>}
      </div>
    )
  }

  const dayColumns: TableColumnsType<AttendanceRow> = Array.from({ length: daysInMonth }, (_, index) => {
    const dayNumber = index + 1
    const date = dayjs(`${monthStr}-${String(dayNumber).padStart(2, '0')}`)
    const dateStr = date.format('YYYY-MM-DD')
    const weekdayCode = WEEKDAY_CODES_BY_JS_DAY[date.day()]
    const isHoliday = monthlyHolidayDates.has(dateStr)
    const isWeeklyRest = !isHoliday && weeklyRestDays.includes(weekdayCode)
    const isToday = dateStr === todayStr

    return {
      title: (
        <div className='text-center leading-tight'>
          <div
            className={`text-[10px] font-normal ${
              isHoliday ? 'text-violet-500' : isWeeklyRest ? 'text-slate-400' : 'text-slate-500'
            }`}
          >
            {WEEKDAY_SHORT_LABELS[date.day()]}
          </div>
          <div
            className={`${
              isHoliday
                ? 'font-bold text-violet-600'
                : isWeeklyRest
                  ? 'font-medium text-slate-400'
                  : 'font-semibold text-slate-700'
            } ${isToday ? 'mx-auto w-6 rounded bg-blue-100 text-blue-700' : ''}`}
          >
            {dayNumber}
          </div>
        </div>
      ),
      key: dateStr,
      width: 82,
      render: (_: unknown, row: AttendanceRow) => {
        const cell = row.cells.find((item) => item.date === dateStr)
        return cell ? renderDayCell(row, cell) : null
      }
    }
  })

  const columns: TableColumnsType<AttendanceRow> = [
    {
      title: 'Nhân viên',
      key: 'employee',
      fixed: 'left',
      width: 160,
      render: (_: unknown, row: AttendanceRow) => (
        <div>
          <div className='font-medium'>{row.employeeCode}</div>
          <div className='text-xs text-slate-500'>{row.fullName}</div>
        </div>
      )
    },
    ...dayColumns,
    {
      title: 'Tổng công',
      key: 'totalWork',
      width: 84,
      align: 'center',
      fixed: 'right',
      render: (_: unknown, row: AttendanceRow) => row.totalWork
    },
    {
      title: 'Tổng OT',
      key: 'totalOt',
      width: 74,
      align: 'center',
      fixed: 'right',
      render: (_: unknown, row: AttendanceRow) => row.totalOt
    },
    {
      title: 'Phép',
      key: 'leaveDays',
      width: 64,
      align: 'center',
      fixed: 'right',
      render: (_: unknown, row: AttendanceRow) => row.leaveDays
    },
    {
      title: 'Không phép',
      key: 'absentDays',
      width: 88,
      align: 'center',
      fixed: 'right',
      render: (_: unknown, row: AttendanceRow) => row.absentDays
    }
  ]

  return (
    <div className='mx-auto flex max-w-7xl flex-col gap-5'>
      <Flex align='flex-start' justify='space-between' gap={16} wrap='wrap'>
        <div>
          <Flex align='center' gap={10}>
            <Flex align='center' justify='center' className='size-10 rounded-xl bg-amber-50 text-amber-600'>
              <CalendarOutlined className='text-lg' />
            </Flex>
            <div>
              <Typography.Title level={3} className='!mb-0'>
                Chấm công
              </Typography.Title>
              <Typography.Text type='secondary'>
                Quản lý công theo tháng, nghỉ hằng tuần, ngày lễ và nhập Excel/CSV.
              </Typography.Text>
            </div>
          </Flex>
        </div>

        <Space wrap>
          <Space.Compact>
            <Button icon={<LeftOutlined />} onClick={() => shiftMonth(-1)} aria-label='Tháng trước' />
            <DatePicker
              picker='month'
              value={month}
              format='MM/YYYY'
              allowClear={false}
              onChange={(value) => value && setMonth(value)}
              style={{ width: 120 }}
            />
            <Button icon={<RightOutlined />} onClick={() => shiftMonth(1)} aria-label='Tháng sau' />
          </Space.Compact>
          <Button
            icon={<ReloadOutlined />}
            onClick={() => setReloadKey((key) => key + 1)}
            loading={loading}
            aria-label='Tải lại'
          />
          <Button icon={<SettingOutlined />} onClick={() => setWeeklyRestOpen(true)} disabled={!table || locked}>
            Nghỉ hằng tuần
          </Button>
          <Button icon={<CalendarOutlined />} onClick={() => setHolidayOpen(true)} disabled={!table || locked}>
            Ngày lễ
          </Button>
          {pendingHolidaySuggestions.length > 0 && (
            <Tag color='gold' className='!m-0'>
              {pendingHolidaySuggestions.length} gợi ý lễ
            </Tag>
          )}
          <Button
            type='primary'
            icon={<UploadOutlined />}
            onClick={() => setImportOpen(true)}
            disabled={!table || locked}
          >
            Nhập Excel/CSV
          </Button>
        </Space>
      </Flex>

      {locked && (
        <Alert
          type='warning'
          showIcon
          message='Tháng này đã chốt lương'
          description='Bảng chấm công đang bị khóa, không thể sửa cho đến khi bảng lương được mở lại.'
        />
      )}

      <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <Flex align='center' justify='space-between'>
            <div>
              <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Nhân viên</div>
              <div className='mt-1 text-2xl font-semibold text-slate-800'>{loading ? '—' : stats.employees}</div>
              <div className='mt-1 text-xs text-slate-400'>{month.format('[Tháng] MM/YYYY')}</div>
            </div>
            <Flex align='center' justify='center' className='size-10 rounded-xl bg-blue-50 text-blue-600'>
              <TeamOutlined />
            </Flex>
          </Flex>
        </Card>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Tổng công</div>
          <div className='mt-1 text-2xl font-semibold text-emerald-600'>
            {loading ? '—' : formatAttendanceNumber(stats.totalWork)}
          </div>
          <div className='mt-1 text-xs text-slate-400'>Cộng toàn bộ nhân viên</div>
        </Card>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Giờ làm thêm</div>
          <div className='mt-1 text-2xl font-semibold text-violet-600'>
            {loading ? '—' : formatAttendanceNumber(stats.totalOt)}
          </div>
          <div className='mt-1 text-xs text-slate-400'>Tổng OT trong tháng</div>
        </Card>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <Flex align='center' justify='space-between'>
            <div>
              <div className='text-xs font-medium tracking-wide text-slate-500 uppercase'>Ngày công chuẩn</div>
              <div className='mt-1 flex items-center gap-2'>
                <InputNumber
                  min={1}
                  max={31}
                  value={standardDaysDraft ?? undefined}
                  onChange={(value) => setStandardDaysDraft(value)}
                  disabled={locked || !table}
                  style={{ width: 72 }}
                />
                <Button size='small' onClick={handleSaveStandardDays} disabled={locked || !table}>
                  Lưu
                </Button>
                <Button size='small' type='link' onClick={handleRecalculateStandardDays} disabled={locked || !table}>
                  Tính lại
                </Button>
              </div>
              <div className='mt-1 text-xs text-slate-400'>Dùng để tính lương</div>
            </div>
            <Flex align='center' justify='center' className='size-10 rounded-xl bg-amber-50 text-amber-600'>
              <ClockCircleOutlined />
            </Flex>
          </Flex>
        </Card>
      </div>

      <div className='grid gap-3 lg:grid-cols-2'>
        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <Flex align='flex-start' justify='space-between' gap={12} wrap='wrap'>
            <div>
              <div className='text-sm font-semibold text-slate-700'>Nghỉ hằng tuần</div>
              <div className='mt-1 text-xs text-slate-400'>
                Ngày nghỉ không tính công, không tính vắng; làm thêm sẽ được tính OT.
              </div>
            </div>
            <Button
              size='small'
              icon={<SettingOutlined />}
              onClick={() => setWeeklyRestOpen(true)}
              disabled={!table || locked}
            >
              Cấu hình
            </Button>
          </Flex>
          <div className='mt-3 flex flex-wrap gap-2'>
            {weeklyRestDays.length ? (
              weeklyRestDays.map((code) => (
                <Tag key={code} className='!m-0 !rounded-full !px-3 !py-1'>
                  {dayOfWeekLabel(code)}
                </Tag>
              ))
            ) : (
              <span className='text-sm text-slate-400'>Chưa cấu hình ngày nghỉ hằng tuần.</span>
            )}
          </div>
        </Card>

        <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 18 } }}>
          <Flex align='flex-start' justify='space-between' gap={12} wrap='wrap'>
            <div>
              <Flex align='center' gap={8}>
                <span className='text-sm font-semibold text-slate-700'>Ngày lễ trong tháng</span>
                <Tag color='blue' className='!m-0 !rounded-full'>
                  {table?.holidays?.length ?? 0}
                </Tag>
              </Flex>
              <div className='mt-1 text-xs text-slate-400'>
                Ngày lễ được tính công hưởng nguyên lương và không bị tính là vắng.
              </div>
            </div>
            <Button
              size='small'
              icon={<CalendarOutlined />}
              onClick={() => setHolidayOpen(true)}
              disabled={!table || locked}
            >
              Quản lý
            </Button>
          </Flex>
          <div className='mt-3 flex flex-wrap gap-2'>
            {table?.holidays?.length ? (
              table.holidays.map((holiday) => (
                <Tag key={holiday.date} color='blue' className='!m-0 !rounded-full !px-3 !py-1'>
                  {dayjs(holiday.date).format('DD/MM')} · {holiday.name}
                </Tag>
              ))
            ) : (
              <span className='text-sm text-slate-400'>Chưa có ngày lễ nào trong tháng này.</span>
            )}
          </div>
        </Card>
      </div>

      <Card className='!rounded-2xl !border-slate-200/80 !shadow-sm' styles={{ body: { padding: 16 } }}>
        <Flex align='center' justify='space-between' gap={12} wrap='wrap'>
          <div className='flex flex-wrap items-center gap-3'>
            <Segmented
              value={view}
              options={[
                { label: 'Lịch tháng', value: 'calendar' },
                { label: 'Bảng công', value: 'table' }
              ]}
              onChange={(value) => setView(value as AttendanceView)}
            />
            {view === 'table' && (
              <>
                <Input
                  allowClear
                  className='w-64'
                  placeholder='Tìm theo mã hoặc tên nhân viên'
                  value={keyword}
                  onChange={(event) => setKeyword(event.target.value)}
                />
                {normalizedKeyword && (
                  <span className='text-xs text-slate-500'>
                    Hiển thị {visibleRows.length}/{allRows.length} nhân viên
                  </span>
                )}
              </>
            )}
          </div>
          <div className='flex flex-wrap items-center gap-3 text-xs text-slate-600'>
            {ATTENDANCE_LEGEND.map((item) => (
              <span key={item.label} className='flex items-center gap-1.5'>
                <span className={`inline-block h-3.5 w-5 rounded border ${item.swatchClass}`} />
                {item.label}
              </span>
            ))}
          </div>
        </Flex>
      </Card>

      <Card
        className='!rounded-2xl !border-slate-200/80 !shadow-sm'
        styles={{ body: { padding: view === 'table' ? 0 : 16 } }}
      >
        {view === 'calendar' ? (
          <Spin spinning={loading}>
            <AttendanceCalendar
              monthStr={monthStr}
              rows={allRows}
              locked={locked}
              edits={edits}
              onCellChange={handleCellChange}
            />
          </Spin>
        ) : (
          <Table<AttendanceRow>
            rowKey='employeeCode'
            size='small'
            bordered
            loading={loading}
            columns={columns}
            dataSource={visibleRows}
            pagination={false}
            scroll={{ x: 'max-content', y: 520 }}
            locale={{
              emptyText: normalizedKeyword
                ? 'Không tìm thấy nhân viên phù hợp'
                : 'Chưa có nhân viên nào — thêm nhân viên trước khi chấm công'
            }}
          />
        )}
      </Card>

      <div className='sticky bottom-3 z-10 flex justify-end'>
        <div
          className={`flex items-center gap-3 rounded-lg border bg-white/95 px-3 py-2 shadow-md ${
            dirtyCount > 0 ? 'border-amber-300' : 'border-slate-200'
          }`}
        >
          <span className='text-sm text-slate-600'>
            {dirtyCount > 0 ? `Có ${dirtyCount} ô chưa lưu` : 'Chưa có thay đổi cần lưu'}
          </span>
          {dirtyCount > 0 && (
            <Button size='small' onClick={() => setEdits({})}>
              Hủy thay đổi
            </Button>
          )}
          <Tooltip
            title={
              locked
                ? 'Tháng đã khoá, không sửa được chấm công'
                : dirtyCount === 0
                  ? 'Chưa có thay đổi — sửa ô công/OT trước khi lưu'
                  : undefined
            }
          >
            <span className='inline-flex'>
              <Button type='primary' disabled={dirtyCount === 0 || locked} onClick={handleSaveManual}>
                Lưu chấm công
              </Button>
            </span>
          </Tooltip>
        </div>
      </div>

      <WeeklyRestModal
        open={weeklyRestOpen}
        month={monthStr}
        weeklyRestDays={weeklyRestDays}
        onClose={() => setWeeklyRestOpen(false)}
        onSaved={applyTable}
      />
      <HolidayModal
        open={holidayOpen}
        month={monthStr}
        holidays={table?.holidays ?? EMPTY_HOLIDAYS}
        onClose={() => setHolidayOpen(false)}
        onSaved={applyTable}
      />
      <ImportModal
        open={importOpen}
        month={monthStr}
        onClose={() => setImportOpen(false)}
        onImported={() => setReloadKey((key) => key + 1)}
      />
    </div>
  )
}

export default AttendancePage
