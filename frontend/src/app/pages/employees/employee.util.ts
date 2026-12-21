import dayjs, { type Dayjs } from 'dayjs'
import type { Tone } from '@/shared/design-system'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import type { RoleCode } from '@/shared/types/auth.type'
import type {
  ContractType,
  CreateEmployeeRequest,
  Employee,
  Gender,
  UpdateEmployeeRequest
} from '@/shared/types/employee.type'

// Màu Tag cũ của Ant Design (gold/blue/green) đổi sang tone của design system
const CONTRACT_TYPE_META: Record<ContractType, { label: string; tone: Tone }> = {
  PROBATION: { label: 'Thử việc', tone: 'warning' },
  FIXED_TERM: { label: 'Có thời hạn', tone: 'info' },
  INDEFINITE: { label: 'Không thời hạn', tone: 'success' }
}

const contractTypeOptions = (Object.keys(CONTRACT_TYPE_META) as ContractType[]).map((value) => ({
  value,
  label: CONTRACT_TYPE_META[value].label
}))

const genderOptions: { value: Gender; label: string }[] = [
  { value: 'MALE', label: 'Nam' },
  { value: 'FEMALE', label: 'Nữ' },
  { value: 'OTHER', label: 'Khác' }
]

const LINKABLE_ROLES: RoleCode[] = ['HR_STAFF', 'ACCOUNTANT', 'SALES_STAFF', 'WAREHOUSE_STAFF', 'TAX_REVIEWER']

const linkRoleOptions = LINKABLE_ROLES.map((role) => ({
  value: role,
  label: ROLE_LABELS[role]
}))

const MAX_FILE_SIZE = 5 * 1024 * 1024
const CONTRACT_FILE_TYPES = ['application/pdf', 'image/jpeg', 'image/jpg', 'image/png', 'image/webp']
const PHOTO_FILE_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp']
const CONTRACT_ACCEPT = '.pdf,.jpg,.jpeg,.png,.webp'
const PHOTO_ACCEPT = 'image/jpeg,image/png,image/webp'

/** Câu lỗi khi tệp không hợp lệ (giữ nguyên câu cũ), null khi hợp lệ */
const getEmployeeFileError = (file: File, imagesOnly: boolean): string | null => {
  if (file.size > MAX_FILE_SIZE) return 'Kích thước tệp không được vượt quá 5MB'
  const allowedTypes = imagesOnly ? PHOTO_FILE_TYPES : CONTRACT_FILE_TYPES
  if (!allowedTypes.includes(file.type)) {
    return imagesOnly ? 'Chỉ chấp nhận ảnh JPG, PNG hoặc WEBP' : 'Chỉ chấp nhận tệp PDF, JPG, PNG hoặc WEBP'
  }
  return null
}

const inferRoleCodes = (employee: Employee): RoleCode[] => {
  const text = `${employee.department ?? ''} ${employee.position ?? ''}`.toLowerCase()
  if (text.includes('nhân sự') || text.includes('hr')) return ['HR_STAFF']
  if (text.includes('kế toán') || text.includes('tài chính')) return ['ACCOUNTANT']
  if (text.includes('kho')) return ['WAREHOUSE_STAFF']
  if (text.includes('bán hàng') || text.includes('kinh doanh')) return ['SALES_STAFF']
  return []
}

// Luật kiểm tra giữ nguyên Form.Item cũ; email dùng đúng biểu thức của rule type 'email' trong Ant Design
const ID_NUMBER_PATTERN = /^(\d{9}|\d{12})$/
const PHONE_PATTERN = /^0\d{9}$/
const PERSONAL_TAX_CODE_PATTERN = /^\d{10}(\d{3})?$/
const EMAIL_PATTERN =
  /^(([^<>()[\]\\.,;:\s@"]+(\.[^<>()[\]\\.,;:\s@"]+)*)|(".+"))@((\[[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}])|(([a-zA-Z\-0-9\u00A0-\uD7FF\uF900-\uFDCF\uFDF0-\uFFEF]+\.)+[a-zA-Z\u00A0-\uD7FF\uF900-\uFDCF\uFDF0-\uFFEF]{2,}))$/
const isValidEmail = (value: string) => value.length <= 320 && EMAIL_PATTERN.test(value)

/** Giá trị form: ngày là Dayjs (gửi đi đổi lại YYYY-MM-DD như ô `type='date'` cũ), tiền/số là number | null */
interface EmployeeFormValues {
  fullName: string
  dob: Dayjs | null
  gender: Gender | ''
  idNumber: string
  address: string
  phone: string
  email: string
  department: string
  position: string
  startDate: Dayjs | null
  endDate: Dayjs | null
  contractType: ContractType
  baseSalary: number | null
  insuranceNo: string
  insuranceJoinDate: Dayjs | null
  personalTaxCode: string
  bankAccount: string
  dependentsCount: number | null
  insuranceSalary: number | null
  createAccount: boolean
  roleCodes: RoleCode[]
}

const DATE_FORMAT = 'YYYY-MM-DD'
const toDay = (value?: string | null) => (value ? dayjs(value) : null)
const toDateString = (value: Dayjs | null) => (value ? value.format(DATE_FORMAT) : '')

const EMPTY_EMPLOYEE_FORM: EmployeeFormValues = {
  fullName: '',
  dob: null,
  gender: '',
  idNumber: '',
  address: '',
  phone: '',
  email: '',
  department: '',
  position: '',
  startDate: null,
  endDate: null,
  contractType: 'PROBATION',
  baseSalary: null,
  insuranceNo: '',
  insuranceJoinDate: null,
  personalTaxCode: '',
  bankAccount: '',
  dependentsCount: null,
  insuranceSalary: null,
  createAccount: false,
  roleCodes: []
}

/** Giá trị mở form: thêm mới (thử việc, bắt đầu hôm nay) hoặc điền sẵn hồ sơ khi sửa, như openCreate/openEdit cũ */
const getEmployeeFormValues = (employee: Employee | null): EmployeeFormValues => {
  if (!employee) {
    return {
      ...EMPTY_EMPLOYEE_FORM,
      contractType: 'PROBATION',
      // Giữ cách tính cũ: ngày theo UTC của toISOString
      startDate: toDay(new Date().toISOString().slice(0, 10)),
      createAccount: false,
      roleCodes: []
    }
  }
  return {
    fullName: employee.fullName,
    dob: toDay(employee.dob),
    gender: employee.gender ?? '',
    idNumber: employee.idNumber ?? '',
    address: employee.address ?? '',
    phone: employee.phone ?? '',
    email: employee.email ?? '',
    department: employee.department ?? '',
    position: employee.position ?? '',
    startDate: toDay(employee.startDate),
    endDate: toDay(employee.endDate),
    contractType: employee.contractType,
    baseSalary: employee.baseSalary,
    insuranceNo: employee.insuranceNo ?? '',
    insuranceJoinDate: toDay(employee.insuranceJoinDate),
    personalTaxCode: employee.personalTaxCode ?? '',
    bankAccount: employee.bankAccount ?? '',
    dependentsCount: employee.dependentsCount ?? 0,
    insuranceSalary: employee.insuranceSalary ?? null,
    createAccount: false,
    roleCodes: []
  }
}

/** Ngày nghỉ việc phải sau hoặc bằng ngày bắt đầu (so chuỗi YYYY-MM-DD như validator cũ) */
const validateEndDate = (endDate: Dayjs | null, startDate: Dayjs | null) => {
  const value = toDateString(endDate)
  const start = toDateString(startDate)
  if (!value || !start || value >= start) return true
  return 'Ngày nghỉ việc phải sau hoặc bằng ngày bắt đầu'
}

/** Payload tạo mới, giữ nguyên quy tắc trim và null/undefined của handleSubmit cũ */
const buildCreatePayload = (values: EmployeeFormValues): CreateEmployeeRequest => ({
  fullName: values.fullName?.trim(),
  dob: toDateString(values.dob) || null,
  gender: values.gender || undefined,
  idNumber: values.idNumber?.trim() || null,
  address: values.address?.trim() || undefined,
  phone: values.phone?.trim() || undefined,
  email: values.email?.trim() || undefined,
  department: values.department?.trim() || undefined,
  position: values.position?.trim() || undefined,
  startDate: toDateString(values.startDate),
  contractType: values.contractType,
  baseSalary: values.baseSalary as number,
  insuranceNo: values.insuranceNo?.trim() || undefined,
  insuranceJoinDate: toDateString(values.insuranceJoinDate) || null,
  personalTaxCode: values.personalTaxCode?.trim() || null,
  bankAccount: values.bankAccount?.trim() || undefined,
  dependentsCount: values.dependentsCount ?? 0,
  insuranceSalary: values.insuranceSalary ?? null,
  createAccount: Boolean(values.createAccount),
  roleCodes: values.createAccount ? (values.roleCodes ?? []) : []
})

const buildUpdatePayload = (values: EmployeeFormValues): UpdateEmployeeRequest => {
  const payload = buildCreatePayload(values)
  return {
    fullName: payload.fullName,
    dob: payload.dob,
    gender: payload.gender,
    idNumber: payload.idNumber,
    address: payload.address,
    phone: payload.phone,
    email: payload.email,
    department: payload.department,
    position: payload.position,
    startDate: payload.startDate,
    endDate: toDateString(values.endDate) || null,
    contractType: payload.contractType,
    baseSalary: payload.baseSalary,
    insuranceNo: payload.insuranceNo,
    insuranceJoinDate: payload.insuranceJoinDate,
    personalTaxCode: payload.personalTaxCode,
    bankAccount: payload.bankAccount,
    dependentsCount: payload.dependentsCount,
    insuranceSalary: payload.insuranceSalary
  }
}

export type { EmployeeFormValues }
export {
  CONTRACT_ACCEPT,
  CONTRACT_TYPE_META,
  EMPTY_EMPLOYEE_FORM,
  ID_NUMBER_PATTERN,
  PERSONAL_TAX_CODE_PATTERN,
  PHONE_PATTERN,
  PHOTO_ACCEPT,
  buildCreatePayload,
  buildUpdatePayload,
  contractTypeOptions,
  genderOptions,
  getEmployeeFileError,
  getEmployeeFormValues,
  inferRoleCodes,
  isValidEmail,
  linkRoleOptions,
  validateEndDate
}
