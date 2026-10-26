import { useEffect } from 'react'
import { Alert, App, Button, Flex, Modal, Typography } from 'antd'
import {
  EditOutlined,
  ExclamationCircleOutlined,
  InfoCircleOutlined,
  MailOutlined,
  UserAddOutlined
} from '@ant-design/icons'
import { useForm } from 'react-hook-form'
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
  const { message } = App.useApp()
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
    message.success('Đã tạo mật khẩu ngẫu nhiên')
  }

  const handleCopyPassword = async () => {
    const password = getValues('password')
    if (!password) return

    try {
      await navigator.clipboard.writeText(password)
      message.success('Đã sao chép mật khẩu')
    } catch {
      message.error('Không thể sao chép mật khẩu')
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
        employeeId: values.employeeId ?? null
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
    <Modal
      open={open}
      onCancel={onCancel}
      width={720}
      maskClosable={!isSubmitting}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-10 rounded-xl bg-blue-50 text-lg text-blue-600'>
            {isEditing ? <EditOutlined /> : <UserAddOutlined />}
          </Flex>
          <div>
            <div className='text-base font-semibold'>{isEditing ? 'Cập nhật tài khoản' : 'Thêm tài khoản mới'}</div>
            <div className='text-xs font-normal text-slate-500'>
              {isEditing
                ? 'Thay đổi hồ sơ và vai trò của người dùng'
                : 'Tạo tài khoản đăng nhập và gửi mật khẩu qua email'}
            </div>
          </div>
        </Flex>
      }
      footer={
        <Flex justify='flex-end' gap={8}>
          <Button onClick={onCancel} disabled={isSubmitting}>
            Hủy
          </Button>
          <Button
            type='primary'
            loading={isSubmitting}
            onClick={handleSave}
            icon={isEditing ? <EditOutlined /> : <UserAddOutlined />}
          >
            {isEditing ? 'Lưu thay đổi' : 'Tạo tài khoản'}
          </Button>
        </Flex>
      }
    >
      <div className='mt-4 max-h-[65vh] overflow-y-auto pr-1'>
        <form onSubmit={handleSave} noValidate className='flex flex-col gap-4'>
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
            <Alert
              type='warning'
              showIcon
              icon={<ExclamationCircleOutlined />}
              message='Bạn đang cập nhật tài khoản của chính mình'
              description='Hãy cân nhắc khi thay đổi vai trò, vì có thể làm mất quyền truy cập màn hình quản trị sau khi phiên hiện tại kết thúc.'
            />
          )}

          {isEditing && rolesChanged && (
            <Alert
              type='info'
              showIcon
              icon={<InfoCircleOutlined />}
              message='Thay đổi vai trò sẽ thu hồi phiên đăng nhập cũ'
              description='Người dùng cần đăng nhập lại để nhận quyền mới. Họ tên và số điện thoại được cập nhật ngay.'
            />
          )}

          {!isEditing && (
            <Alert
              type='info'
              showIcon
              icon={<MailOutlined />}
              message='Tài khoản mới nhận mật khẩu qua email'
              description='Sau khi tạo, hệ thống tự gửi thông tin đăng nhập tới email đã nhập. Hãy kiểm tra kỹ địa chỉ email trước khi lưu.'
            />
          )}

          <Typography.Text className='text-xs text-slate-400'>
            Tên đăng nhập và email không thể thay đổi sau khi tạo. Liên hệ Quản trị viên nếu cần cấp lại tài khoản.
          </Typography.Text>
        </form>
      </div>
    </Modal>
  )
}

export default AdminUserFormModal
