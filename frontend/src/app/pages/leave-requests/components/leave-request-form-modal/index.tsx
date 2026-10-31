import { useEffect, useRef } from 'react'
import type { Dayjs } from 'dayjs'
import { Controller, useForm } from 'react-hook-form'
import { Button, Combobox, DatePicker, Dialog, Field, Select, Textarea } from '@/shared/design-system'
import type { Employee } from '@/shared/types/employee.type'
import type { CreateLeaveRequestPayload, LeaveType } from '@/shared/types/leave-request.type'
import { leaveTypeOptions } from '../../leave-request.util'

interface LeaveRequestFormValues {
  employee: Employee | null
  leaveType: LeaveType | ''
  startDate: Dayjs | null
  endDate: Dayjs | null
  reason: string
}

type DateField = 'startDate' | 'endDate'

interface LeaveRequestFormModalProps {
  open: boolean
  /** Nhân sự / chủ cửa hàng được đăng ký nghỉ hộ nhân viên */
  canChooseEmployee: boolean
  employees: Employee[]
  loadingEmployees: boolean
  onSearchEmployees: (search?: string) => void
  onCancel: () => void
  /** Trang cha gọi API và tự đóng hộp khi gửi thành công; lỗi thì hộp vẫn mở */
  onSubmit: (payload: CreateLeaveRequestPayload, employeeId?: number) => Promise<void>
}

const FORM_ID = 'leave-request-form'
const REASON_MAX = 500
const API_DATE = 'YYYY-MM-DD'

const EMPTY_VALUES: LeaveRequestFormValues = {
  employee: null,
  leaveType: '',
  startDate: null,
  endDate: null,
  reason: ''
}

const LeaveRequestFormModal = ({
  open,
  canChooseEmployee,
  employees,
  loadingEmployees,
  onSearchEmployees,
  onCancel,
  onSubmit
}: LeaveRequestFormModalProps) => {
  const {
    control,
    register,
    handleSubmit,
    reset,
    setError,
    clearErrors,
    watch,
    formState: { errors, isSubmitting }
  } = useForm<LeaveRequestFormValues>({ defaultValues: EMPTY_VALUES })

  // Câu lỗi khi gõ ngày sai. Ô ngày trả null cho cả ô trống lẫn chữ sai, nên phải nhớ lỗi ở đây để chặn gửi;
  // dùng ref vì Enter có thể gửi form trước khi kịp render lại
  const inputErrors = useRef<Partial<Record<DateField, string>>>({})
  const handleInvalidChange = (field: DateField, message: string | null) => {
    const previous = inputErrors.current[field]
    if (message) {
      inputErrors.current[field] = message
      setError(field, { type: 'input', message })
    } else {
      delete inputErrors.current[field]
      if (previous) clearErrors(field)
    }
  }

  // Mỗi lần mở là một form mới, như destroyOnClose trước đây
  useEffect(() => {
    if (!open) return
    inputErrors.current = {}
    reset(EMPTY_VALUES)
  }, [open, reset])

  const reasonLength = watch('reason').length

  const handleSave = handleSubmit(async (values) => {
    if (!values.leaveType || !values.startDate || !values.endDate) return
    const payload: CreateLeaveRequestPayload = {
      leaveType: values.leaveType,
      startDate: values.startDate.format(API_DATE),
      endDate: values.endDate.format(API_DATE),
      reason: values.reason
    }
    await onSubmit(payload, values.employee?.id)
  })

  return (
    <Dialog
      open={open}
      icon='file-text'
      title='Tạo đơn nghỉ phép'
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button variant='primary' type='submit' form={FORM_ID} loading={isSubmitting}>
            Gửi đơn
          </Button>
        </>
      }
    >
      <form id={FORM_ID} onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        {canChooseEmployee && (
          <Field label='Đăng ký cho' hint='Để trống nếu tự đăng ký cho mình. Chọn nhân viên khi đăng ký nghỉ hộ.'>
            <Controller
              control={control}
              name='employee'
              render={({ field }) => (
                <Combobox<Employee>
                  aria-label='Đăng ký cho'
                  value={field.value}
                  onChange={field.onChange}
                  options={employees}
                  getKey={(employee) => employee.id}
                  getLabel={(employee) => `${employee.code} · ${employee.fullName}`}
                  onSearch={(value) => onSearchEmployees(value.trim() || undefined)}
                  loading={loadingEmployees}
                  placeholder='Tự đăng ký cho mình'
                />
              )}
            />
          </Field>
        )}

        <Field label='Loại nghỉ' htmlFor='leave-request-type' required error={errors.leaveType?.message}>
          <Select
            id='leave-request-type'
            options={leaveTypeOptions}
            placeholder='Chọn loại nghỉ'
            error={Boolean(errors.leaveType)}
            {...register('leaveType', { required: 'Chọn loại nghỉ' })}
          />
        </Field>

        <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
          <Field label='Từ ngày' htmlFor='leave-request-start' required error={errors.startDate?.message}>
            <Controller
              control={control}
              name='startDate'
              rules={{
                // Đổi ngày bắt đầu thì kiểm lại ngày kết thúc, như dependencies cũ
                deps: ['endDate'],
                validate: (value) => inputErrors.current.startDate ?? (value ? true : 'Chọn ngày bắt đầu')
              }}
              render={({ field }) => (
                <DatePicker
                  id='leave-request-start'
                  value={field.value}
                  onChange={field.onChange}
                  onInvalidChange={(message) => handleInvalidChange('startDate', message)}
                  error={Boolean(errors.startDate)}
                />
              )}
            />
          </Field>
          <Field label='Đến ngày' htmlFor='leave-request-end' required error={errors.endDate?.message}>
            <Controller
              control={control}
              name='endDate'
              rules={{
                validate: (value, values) => {
                  if (inputErrors.current.endDate) return inputErrors.current.endDate
                  if (!value) return 'Chọn ngày kết thúc'
                  // Cùng ngày vẫn hợp lệ (luật cũ: kết thúc >= bắt đầu)
                  if (!values.startDate || !value.isBefore(values.startDate, 'day')) return true
                  return 'Ngày kết thúc phải sau ngày bắt đầu'
                }
              }}
              render={({ field }) => (
                // Không đặt minDate: ngày trước ngày bắt đầu vẫn vào luật ở trên để báo đúng câu lỗi cũ
                <DatePicker
                  id='leave-request-end'
                  value={field.value}
                  onChange={field.onChange}
                  onInvalidChange={(message) => handleInvalidChange('endDate', message)}
                  error={Boolean(errors.endDate)}
                />
              )}
            />
          </Field>
        </div>

        <Field
          label='Lý do'
          htmlFor='leave-request-reason'
          required
          error={errors.reason?.message}
          hint={
            <span className={reasonLength >= REASON_MAX - 20 ? 'text-amber-600' : undefined}>
              {reasonLength}/{REASON_MAX}
            </span>
          }
        >
          <Textarea
            id='leave-request-reason'
            rows={3}
            maxLength={REASON_MAX}
            placeholder='Mô tả lý do nghỉ phép'
            error={Boolean(errors.reason)}
            {...register('reason', { required: 'Nhập lý do nghỉ' })}
          />
        </Field>
      </form>
    </Dialog>
  )
}

export default LeaveRequestFormModal
