import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { Alert, Button, Dialog } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import type {
  AdminUser,
  CreateAdminUserRequest,
  EmployeeLinkOption,
  UpdateAdminUserRequest
} from '@/shared/types/admin-user.type'
import { ALL_ROLES, HR_ASSIGNABLE_ROLES } from '../../admin-user.constant'
import { buildDefaultValues, generatePassword } from './admin-user-form.util'
import type { AdminUserFormValues } from './admin-user-form.type'
import AccountSummary from './components/account-summary'
import AccountFields from './components/account-fields'
import EmployeeLinkPicker from './components/employee-link-picker'
import RolePicker from './components/role-picker'

interface AdminUserFormModalProps {
  open: boolean
  user: AdminUser | null
  currentUserId: number
  actorIsPrivileged: boolean
  onCancel: () => void
  onCreate: (payload: CreateAdminUserRequest) => Promise<boolean>
  onUpdate: (userId: number, payload: UpdateAdminUserRequest) => Promise<boolean>
}

const AdminUserFormModal = ({
  open,
  user,
  currentUserId,
  actorIsPrivileged,
  onCancel,
  onCreate,
  onUpdate
}: AdminUserFormModalProps) => {
  const isEditing = Boolean(user)
  const { showSuccess, showError } = useNotificationHook()
  const {
    control,
    handleSubmit,
    reset,
    setValue,
    getValues,
    watch,
    formState: { errors, isSubmitting }
  } = useForm<AdminUserFormValues>({ defaultValues: buildDefaultValues(user) })

  const fullname = watch('fullname')
  const roles = watch('roles') ?? []
  const availableRoles = actorIsPrivileged ? ALL_ROLES : HR_ASSIGNABLE_ROLES

  useEffect(() => {
    if (open) reset(buildDefaultValues(user))
  }, [open, user, reset])

  const rolesChanged = Boolean(
    isEditing && user && (roles.length !== user.roles.length || roles.some((role) => !user.roles.includes(role)))
  )
  const isEditingSelf = isEditing && user?.id === currentUserId

  const handleGeneratePassword = () => {
    setValue('password', generatePassword(), { shouldDirty: true, shouldValidate: true })
    showSuccess('Đã tạo mật khẩu ngẫu nhiên')
  }

  const handleCopyPassword = async () => {
    const password = getValues('password')
    if (!password) return

    try {
      await navigator.clipboard.writeText(password)
      showSuccess('Đã sao chép mật khẩu')
    } catch {
      showError('Không thể sao chép mật khẩu')
    }
  }

  const handleSelectEmployee = (employee: EmployeeLinkOption | null) => {
    if (!employee || isEditing) return
    setValue('fullname', employee.fullName, { shouldDirty: true, shouldValidate: true })
    if (employee.email) setValue('email', employee.email, { shouldDirty: true, shouldValidate: true })
    if (!getValues('username')) {
      setValue('username', employee.code.toLowerCase(), { shouldDirty: true, shouldValidate: true })
    }
  }

  const handleSave = handleSubmit(async (values) => {
    if (user) {
      const isSaved = await onUpdate(user.id, {
        fullname: values.fullname.trim(),
        phone: values.phone.trim() || undefined,
        roles: values.roles,
        employeeId: values.employeeId ?? null,
        ...(values.unlinkEmployee ? { unlinkEmployee: true } : {})
      })
      if (isSaved) onCancel()
      return
    }

    const isSaved = await onCreate({
      fullname: values.fullname.trim(),
      username: values.username.trim(),
      password: values.password,
      email: values.email.trim(),
      phone: values.phone.trim() || null,
      roles: values.roles,
      employeeId: values.employeeId ?? null
    })
    if (isSaved) onCancel()
  })

  return (
    <Dialog
      open={open}
      size='lg'
      icon={isEditing ? 'edit' : 'user-add'}
      title={isEditing ? 'Cập nhật tài khoản' : 'Thêm tài khoản mới'}
      description={
        isEditing ? 'Thay đổi hồ sơ và vai trò của người dùng' : 'Tạo tài khoản đăng nhập và gửi mật khẩu qua email'
      }
      // Đang lưu thì không cho đóng bằng Esc, nền hay nút X (thay maskClosable của Modal cũ)
      onClose={isSubmitting ? undefined : onCancel}
      footer={
        <>
          <Button variant='secondary' onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button
            variant='primary'
            type='submit'
            form='admin-user-form'
            loading={isSubmitting}
            icon={isEditing ? 'edit' : 'user-add'}
          >
            {isEditing ? 'Lưu thay đổi' : 'Tạo tài khoản'}
          </Button>
        </>
      }
    >
      <form id='admin-user-form' onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
        <AccountSummary user={user} fullname={fullname} />

        <AccountFields
          control={control}
          errors={errors}
          isEditing={isEditing}
          onGeneratePassword={handleGeneratePassword}
          onCopyPassword={handleCopyPassword}
        />

        <EmployeeLinkPicker
          control={control}
          setValue={setValue}
          open={open}
          isEditing={isEditing}
          targetUserId={user?.id}
          onSelectEmployee={handleSelectEmployee}
          error={errors.employeeId?.message}
        />

        <RolePicker
          control={control}
          availableRoles={availableRoles}
          actorIsPrivileged={actorIsPrivileged}
          error={errors.roles?.message}
        />

        {isEditing && isEditingSelf && (
          <Alert tone='warning' title='Bạn đang cập nhật tài khoản của chính mình'>
            Hãy cân nhắc khi thay đổi vai trò, vì có thể làm mất quyền truy cập màn hình quản trị sau khi phiên hiện tại
            kết thúc.
          </Alert>
        )}

        {isEditing && rolesChanged && (
          <Alert tone='info' title='Thay đổi vai trò sẽ thu hồi phiên đăng nhập cũ'>
            Người dùng cần đăng nhập lại để nhận quyền mới. Họ tên và số điện thoại được cập nhật ngay.
          </Alert>
        )}

        {!isEditing && (
          <Alert tone='info' icon='mail' title='Tài khoản mới nhận mật khẩu qua email'>
            Sau khi tạo, hệ thống tự gửi thông tin đăng nhập tới email đã nhập. Hãy kiểm tra kỹ địa chỉ email trước khi
            lưu.
          </Alert>
        )}

        <p className='text-text-muted text-xs'>
          Tên đăng nhập và email không thể thay đổi sau khi tạo. Liên hệ Quản trị viên nếu cần cấp lại tài khoản.
        </p>
      </form>
    </Dialog>
  )
}

export default AdminUserFormModal
