import dayjs, { type Dayjs } from 'dayjs'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  ATTENDANCE_LEGEND_ITEMS,
  buildFieldKey,
  describeFieldError,
  type AttendanceField,
  type AttendanceFieldErrors
} from '@/app/pages/attendances/attendance-page.util'
import AttendanceCalendar from '@/app/pages/attendances/components/attendance-calendar'
import AttendanceTableView from '@/app/pages/attendances/components/attendance-table'
import HolidayModal from '@/app/pages/attendances/components/holiday-modal'
import ImportModal from '@/app/pages/attendances/components/import-modal'
import WeeklyRestModal from '@/app/pages/attendances/components/weekly-rest-modal'
import {
  Alert,
  Button,
  Card,
  Field,
  Icon,
  IconButton,
  MonthPicker,
  NumberInput,
  PageHeader,
  SearchInput,
  SegmentedControl,
  StatCard,
  StateView,
  Tag,
  Tooltip
} from '@/shared/design-system'
import { dayOfWeekLabel } from '@/shared/constants/attendance.constant'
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
import { buildCellKey, formatAttendanceNumber, normalizeSearchText } from '@/shared/utils/attendance.util'
import { getErrorMessage } from '@/shared/utils/error.util'

type AttendanceView = 'calendar' | 'table'

// Hằng số dùng chung để tránh tạo mảng mới mỗi lần render
const EMPTY_WEEKLY_REST_DAYS: DayOfWeekCode[] = []
const EMPTY_HOLIDAYS: AttendanceHoliday[] = []
const EMPTY_ROWS: AttendanceRow[] = []

const VIEW_OPTIONS: { value: AttendanceView; label: string }[] = [
  { value: 'calendar', label: 'Lịch tháng' },
  { value: 'table', label: 'Bảng công' }
]

const AttendancePage = () => {
  const { showSuccess, showError } = useNotificationHook()
  const { start, finish } = useLoadingHook()
  const [view, setView] = useState<AttendanceView>('calendar')
  const [month, setMonth] = useState<Dayjs>(() => dayjs().startOf('month'))
  // Ô tháng gõ sai thì hiện lại tháng đang xem (như DatePicker cũ không cho xóa), câu lỗi giữ dưới ô
  const [monthError, setMonthError] = useState<string | null>(null)
  const [monthResetKey, setMonthResetKey] = useState(0)
  const [table, setTable] = useState<AttendanceTable | null>(null)
  const [edits, setEdits] = useState<Record<string, AttendanceEdit>>({})
  // Ô công/OT gõ sai: NumberInput trả null nên phải giữ câu lỗi riêng để chặn lưu
  const [fieldErrors, setFieldErrors] = useState<AttendanceFieldErrors>({})
  const [cellResetKey, setCellResetKey] = useState(0)
  const [loading, setLoading] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [standardDaysDraft, setStandardDaysDraft] = useState<number | null>(null)
  const [standardDaysError, setStandardDaysError] = useState<string | null>(null)
  const [standardResetKey, setStandardResetKey] = useState(0)
  const [weeklyRestOpen, setWeeklyRestOpen] = useState(false)
  const [holidayOpen, setHolidayOpen] = useState(false)
  const [importOpen, setImportOpen] = useState(false)
  const [keyword, setKeyword] = useState('')
  const [holidaySuggestions, setHolidaySuggestions] = useState<AttendanceHoliday[]>([])

  const monthStr = month.format('YYYY-MM')
  const locked = table?.locked ?? false
  const dirtyCount = Object.keys(edits).length
  const fieldErrorList = Object.values(fieldErrors)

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

  // Bỏ mọi ô chưa lưu và chữ gõ dở trong các ô số
  const clearDrafts = () => {
    setEdits({})
    setFieldErrors({})
    setCellResetKey((key) => key + 1)
  }

  const applyStandardDays = (value: number) => {
    setStandardDaysDraft(value)
    setStandardDaysError(null)
    setStandardResetKey((key) => key + 1)
  }

  useEffect(() => {
    let ignore = false
    const load = async () => {
      setLoading(true)
      try {
        const response = await attendanceService.getTable(monthStr)
        if (ignore) return
        setTable(response.data.data)
        // như clearDrafts + applyStandardDays, viết thẳng để effect chỉ phụ thuộc hàm set state
        setEdits({})
        setFieldErrors({})
        setCellResetKey((key) => key + 1)
        setStandardDaysDraft(response.data.data.standardDays)
        setStandardDaysError(null)
        setStandardResetKey((key) => key + 1)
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
    applyStandardDays(nextTable.standardDays)
    clearDrafts()
  }

  const changeMonth = (next: Dayjs) => {
    setMonthError(null)
    setMonth(next.startOf('month'))
  }

  const shiftMonth = (offset: number) => changeMonth(month.add(offset, 'month'))

  const handleMonthPicked = (value: Dayjs | null) => {
    if (value) {
      changeMonth(value)
      return
    }
    setMonthResetKey((key) => key + 1)
  }

  const handleCellChange = (row: AttendanceRow, cell: AttendanceCell, patch: AttendanceCellPatch) => {
    if (cell.date > dayjs().format('YYYY-MM-DD')) return
    const key = buildCellKey(row.employeeCode, cell.date)
    // Giá trị mới của ô (bấm nút nhanh, đổi loại ngày, gõ số hợp lệ) thay cho chữ gõ sai trước đó;
    // gõ sai thì NumberInput báo lại lỗi ngay sau lần đổi này
    if ('workAmount' in patch || 'otHours' in patch) {
      setFieldErrors((prev) => {
        const next = { ...prev }
        if ('workAmount' in patch) delete next[buildFieldKey(key, 'work')]
        if ('otHours' in patch) delete next[buildFieldKey(key, 'ot')]
        return next
      })
    }
    setEdits((prev) => {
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

  const handleFieldInvalid = (
    row: AttendanceRow,
    cell: AttendanceCell,
    field: AttendanceField,
    message: string | null
  ) => {
    const fieldKey = buildFieldKey(buildCellKey(row.employeeCode, cell.date), field)
    setFieldErrors((prev) => {
      if (message === null) {
        if (!(fieldKey in prev)) return prev
        const next = { ...prev }
        delete next[fieldKey]
        return next
      }
      return { ...prev, [fieldKey]: { employeeCode: row.employeeCode, workDate: cell.date, field, message } }
    })
  }

  const handleSaveManual = async () => {
    // Ô đang gõ sai: không lưu thành ô trống
    if (fieldErrorList.length > 0) return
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
    if (standardDaysError) return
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

  const monthlyHolidayDates = useMemo(
    () => new Set((table?.holidays ?? EMPTY_HOLIDAYS).map((holiday) => holiday.date)),
    [table]
  )
  const weeklyRestDays = table?.weeklyRestDays ?? EMPTY_WEEKLY_REST_DAYS
  const pendingHolidaySuggestions = holidaySuggestions.filter((suggestion) => !monthlyHolidayDates.has(suggestion.date))
  const writeDisabled = !table || locked

  const saveDisabledReason = locked
    ? 'Tháng đã khoá, không sửa được chấm công'
    : dirtyCount === 0
      ? 'Chưa có thay đổi — sửa ô công/OT trước khi lưu'
      : undefined
  const saveButton = (
    <Button
      variant='primary'
      disabled={dirtyCount === 0 || locked || fieldErrorList.length > 0}
      onClick={handleSaveManual}
    >
      Lưu chấm công
    </Button>
  )

  // Tải lần đầu thì hiện trạng thái đang tải; tải lại khi đã có bảng thì giữ lịch (và nhân viên đang chọn) như Spin cũ
  let mainContent: ReactNode
  if (loading && !table) {
    mainContent = <StateView kind='loading' compact />
  } else if (!table) {
    mainContent = (
      <StateView
        kind='error'
        compact
        description='Không tải được bảng chấm công của tháng này.'
        actions={
          <Button icon='reload' onClick={() => setReloadKey((key) => key + 1)}>
            Thử lại
          </Button>
        }
      />
    )
  } else if (view === 'calendar') {
    mainContent = (
      <AttendanceCalendar
        monthStr={monthStr}
        rows={allRows}
        locked={locked}
        edits={edits}
        onCellChange={handleCellChange}
        fieldErrors={fieldErrors}
        onFieldInvalid={handleFieldInvalid}
        resetKey={cellResetKey}
      />
    )
  } else {
    mainContent = (
      <AttendanceTableView
        monthStr={monthStr}
        daysInMonth={table.daysInMonth}
        rows={visibleRows}
        locked={locked}
        edits={edits}
        holidayDates={monthlyHolidayDates}
        weeklyRestDays={weeklyRestDays}
        emptyText={
          normalizedKeyword
            ? 'Không tìm thấy nhân viên phù hợp'
            : 'Chưa có nhân viên nào — thêm nhân viên trước khi chấm công'
        }
        fieldErrors={fieldErrors}
        resetKey={cellResetKey}
        onCellChange={handleCellChange}
        onFieldInvalid={handleFieldInvalid}
      />
    )
  }

  return (
    <div className='flex w-full min-w-0 flex-col gap-5'>
      <PageHeader
        title='Chấm công'
        description='Quản lý công theo tháng, nghỉ hằng tuần, ngày lễ và nhập Excel/CSV.'
        actions={
          <>
            <div className='flex items-start gap-1'>
              <IconButton icon='left' label='Tháng trước' variant='secondary' onClick={() => shiftMonth(-1)} />
              <Field htmlFor='attendance-month' error={monthError} className='w-36'>
                <MonthPicker
                  id='attendance-month'
                  aria-label='Chọn tháng chấm công'
                  value={month}
                  onChange={handleMonthPicked}
                  resetKey={monthResetKey}
                  // Lần reset gọi lại với null: bỏ qua để câu lỗi vừa báo không bị xóa
                  onInvalidChange={(message) => {
                    if (message) setMonthError(message)
                  }}
                />
              </Field>
              <IconButton icon='right' label='Tháng sau' variant='secondary' onClick={() => shiftMonth(1)} />
            </div>
            <IconButton
              icon='reload'
              label='Tải lại'
              variant='secondary'
              loading={loading}
              onClick={() => setReloadKey((key) => key + 1)}
            />
            <Button icon='setting' onClick={() => setWeeklyRestOpen(true)} disabled={writeDisabled}>
              Nghỉ hằng tuần
            </Button>
            <Button icon='calendar' onClick={() => setHolidayOpen(true)} disabled={writeDisabled}>
              Ngày lễ
            </Button>
            {pendingHolidaySuggestions.length > 0 && (
              <Tag tone='warning'>{pendingHolidaySuggestions.length} gợi ý lễ</Tag>
            )}
            <Button variant='primary' icon='upload' onClick={() => setImportOpen(true)} disabled={writeDisabled}>
              Nhập Excel/CSV
            </Button>
          </>
        }
      />

      {locked && (
        <Alert tone='warning' title='Tháng này đã chốt lương'>
          Bảng chấm công đang bị khóa, không thể sửa cho đến khi bảng lương được mở lại.
        </Alert>
      )}

      <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
        <StatCard
          label='Nhân viên'
          icon='team'
          value={loading ? '—' : stats.employees}
          footer={<span className='text-text-muted text-xs'>{month.format('[Tháng] MM/YYYY')}</span>}
        />
        <StatCard
          label='Tổng công'
          icon='check-circle'
          value={
            <span className='text-status-success-fg'>{loading ? '—' : formatAttendanceNumber(stats.totalWork)}</span>
          }
          footer={<span className='text-text-muted text-xs'>Cộng toàn bộ nhân viên</span>}
        />
        <StatCard
          label='Giờ làm thêm'
          icon='field-time'
          value={<span className='text-blue-700'>{loading ? '—' : formatAttendanceNumber(stats.totalOt)}</span>}
          footer={<span className='text-text-muted text-xs'>Tổng OT trong tháng</span>}
        />
        <div className='sb-stat'>
          <span className='sb-stat__label'>
            <Icon name='clock-circle' size={13} />
            <label htmlFor='attendance-standard-days'>Ngày công chuẩn</label>
          </span>
          <div className='flex flex-wrap items-center gap-2'>
            <NumberInput
              id='attendance-standard-days'
              className='w-20'
              min={1}
              max={31}
              value={standardDaysDraft}
              disabled={writeDisabled}
              error={Boolean(standardDaysError)}
              resetKey={standardResetKey}
              onChange={setStandardDaysDraft}
              onInvalidChange={setStandardDaysError}
            />
            <Button
              size='sm'
              aria-label='Lưu ngày công chuẩn'
              onClick={handleSaveStandardDays}
              disabled={writeDisabled || Boolean(standardDaysError)}
            >
              Lưu
            </Button>
            <Button size='sm' variant='link' onClick={handleRecalculateStandardDays} disabled={writeDisabled}>
              Tính lại
            </Button>
          </div>
          {standardDaysError ? (
            <span className='text-status-danger-fg text-xs' role='alert'>
              {standardDaysError}
            </span>
          ) : (
            <span className='text-text-muted text-xs'>Dùng để tính lương</span>
          )}
        </div>
      </div>

      <div className='grid gap-3 lg:grid-cols-2'>
        <Card
          title='Nghỉ hằng tuần'
          subtitle='Ngày nghỉ không tính công, không tính vắng; làm thêm sẽ được tính OT.'
          actions={
            <Button size='sm' icon='setting' onClick={() => setWeeklyRestOpen(true)} disabled={writeDisabled}>
              Cấu hình
            </Button>
          }
        >
          <div className='flex flex-wrap gap-2'>
            {weeklyRestDays.length ? (
              weeklyRestDays.map((code) => <Tag key={code}>{dayOfWeekLabel(code)}</Tag>)
            ) : (
              <span className='text-text-muted text-sm'>Chưa cấu hình ngày nghỉ hằng tuần.</span>
            )}
          </div>
        </Card>

        <Card
          title={
            <>
              Ngày lễ trong tháng
              <Tag tone='info'>{table?.holidays?.length ?? 0}</Tag>
            </>
          }
          subtitle='Ngày lễ được tính công hưởng nguyên lương và không bị tính là vắng.'
          actions={
            <Button size='sm' icon='calendar' onClick={() => setHolidayOpen(true)} disabled={writeDisabled}>
              Quản lý
            </Button>
          }
        >
          <div className='flex flex-wrap gap-2'>
            {table?.holidays?.length ? (
              table.holidays.map((holiday) => (
                <Tag key={holiday.date} tone='info'>
                  {dayjs(holiday.date).format('DD/MM')} · {holiday.name}
                </Tag>
              ))
            ) : (
              <span className='text-text-muted text-sm'>Chưa có ngày lễ nào trong tháng này.</span>
            )}
          </div>
        </Card>
      </div>

      <Card>
        <div className='flex flex-wrap items-center justify-between gap-3'>
          <div className='flex flex-wrap items-center gap-3'>
            <SegmentedControl
              ariaLabel='Cách xem'
              value={view}
              options={VIEW_OPTIONS}
              onChange={(value) => setView(value as AttendanceView)}
            />
            {view === 'table' && (
              <>
                <SearchInput
                  className='w-64'
                  placeholder='Tìm theo mã hoặc tên nhân viên'
                  value={keyword}
                  onChange={setKeyword}
                />
                {normalizedKeyword && (
                  <span className='text-text-muted text-xs'>
                    Hiển thị {visibleRows.length}/{allRows.length} nhân viên
                  </span>
                )}
              </>
            )}
          </div>
          <div className='text-text-secondary flex flex-wrap items-center gap-3 text-xs'>
            {ATTENDANCE_LEGEND_ITEMS.map((item) => (
              <span key={item.label} className='flex items-center gap-1.5'>
                <span className={`rounded-tag inline-block h-3.5 w-5 border ${item.swatchClass}`} />
                {item.label}
              </span>
            ))}
          </div>
        </div>
      </Card>

      <Card flush={view === 'table'}>
        <div aria-busy={loading} className={loading && table ? 'pointer-events-none opacity-60' : undefined}>
          {mainContent}
        </div>
      </Card>

      <div className='sticky bottom-3 z-10 flex justify-end'>
        <div
          className={`rounded-card bg-surface-card/95 flex flex-wrap items-center justify-end gap-3 border px-3 py-2 shadow-md ${
            fieldErrorList.length > 0
              ? 'border-status-danger-border'
              : dirtyCount > 0
                ? 'border-status-warning-border'
                : 'border-border-default'
          }`}
        >
          {fieldErrorList.length > 0 && (
            <span className='text-status-danger-fg text-sm' role='alert'>
              Có {fieldErrorList.length} ô nhập sai, sửa trước khi lưu: {describeFieldError(fieldErrorList[0])}
            </span>
          )}
          <span className='text-text-secondary text-sm'>
            {dirtyCount > 0 ? `Có ${dirtyCount} ô chưa lưu` : 'Chưa có thay đổi cần lưu'}
          </span>
          {(dirtyCount > 0 || fieldErrorList.length > 0) && (
            <Button size='sm' onClick={clearDrafts}>
              Hủy thay đổi
            </Button>
          )}
          {saveDisabledReason ? <Tooltip content={saveDisabledReason}>{saveButton}</Tooltip> : saveButton}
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
