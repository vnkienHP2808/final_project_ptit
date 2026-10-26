import { Button, Flex, Input } from 'antd'
import {
  CopyOutlined,
  IdcardOutlined,
  LockOutlined,
  MailOutlined,
  PhoneOutlined,
  ReloadOutlined,
  UserOutlined
} from '@ant-design/icons'
import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import { FormField, SectionTitle } from '../form-layout'
import type { AdminUserFormValues } from '../../admin-user-form.type'

interface AccountFieldsProps {
  control: Control<AdminUserFormValues>
  errors: FieldErrors<AdminUserFormValues>
  isEditing: boolean
  onGeneratePassword: () => void
  onCopyPassword: () => void
}

const AccountFields = ({ control, errors, isEditing, onGeneratePassword, onCopyPassword }: AccountFieldsProps) => {
  const passwordExtra = !isEditing ? (
    <Flex align='center' gap={2}>
      <Button
        type='link'
        size='small'
        icon={<ReloadOutlined />}
        className='!h-auto !px-1 !text-xs'
        onClick={onGeneratePassword}
      >
        Tạo mật khẩu
      </Button>
      <Button
        type='text'
        size='small'
        icon={<CopyOutlined />}
        className='!h-6 !w-6 !min-w-6'
        onClick={onCopyPassword}
        aria-label='Sao chép mật khẩu'
      />
    </Flex>
  ) : undefined

  return (
    <div className='rounded-2xl border border-slate-200/80 bg-white p-4'>
      <SectionTitle
        icon={<IdcardOutlined />}
        title='Thông tin tài khoản'
        description='Họ tên hiển thị và thông tin liên hệ của người dùng.'
      />

      <div className='mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2'>
        <div className='sm:col-span-2'>
          <FormField label='Họ và tên' required error={errors.fullname?.message}>
            <Controller
              control={control}
              name='fullname'
              rules={{
                validate: (value) => value.trim().length > 0 || 'Vui lòng nhập họ và tên',
                maxLength: { value: 255, message: 'Họ và tên tối đa 255 ký tự' }
              }}
              render={({ field }) => (
                <Input
                  {...field}
                  prefix={<UserOutlined className='text-slate-400' />}
                  placeholder='Ví dụ: Nguyễn Văn An'
                  maxLength={255}
                  status={errors.fullname ? 'error' : undefined}
                />
              )}
            />
          </FormField>
        </div>

        {!isEditing && (
          <>
            <FormField
              label='Tên đăng nhập'
              required
              error={errors.username?.message}
              hint='Chỉ dùng chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang.'
            >
              <Controller
                control={control}
                name='username'
                rules={{
                  validate: (value) => {
                    if (!value.trim()) return 'Vui lòng nhập tên đăng nhập'
                    if (value.trim().length > 50) return 'Tên đăng nhập tối đa 50 ký tự'
                    return (
                      /^[a-zA-Z0-9._-]+$/.test(value.trim()) ||
                      'Tên đăng nhập chỉ gồm chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang'
                    )
                  }
                }}
                render={({ field }) => (
                  <Input
                    {...field}
                    prefix={<IdcardOutlined className='text-slate-400' />}
                    placeholder='Ví dụ: nvan'
                    maxLength={50}
                    autoComplete='off'
                    status={errors.username ? 'error' : undefined}
                  />
                )}
              />
            </FormField>

            <FormField
              label='Email'
              required
              error={errors.email?.message}
              hint='Mật khẩu đăng nhập sẽ được gửi tới email này.'
            >
              <Controller
                control={control}
                name='email'
                rules={{
                  validate: (value) => {
                    if (!value.trim()) return 'Vui lòng nhập email'
                    if (value.trim().length > 100) return 'Email tối đa 100 ký tự'
                    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()) || 'Email không đúng định dạng'
                  }
                }}
                render={({ field }) => (
                  <Input
                    {...field}
                    prefix={<MailOutlined className='text-slate-400' />}
                    placeholder='Ví dụ: nvan@congty.vn'
                    maxLength={100}
                    autoComplete='off'
                    status={errors.email ? 'error' : undefined}
                  />
                )}
              />
            </FormField>
          </>
        )}

        <FormField
          label='Số điện thoại'
          error={errors.phone?.message}
          hint={isEditing ? 'Để trống để giữ nguyên số điện thoại hiện tại.' : 'Không bắt buộc.'}
        >
          <Controller
            control={control}
            name='phone'
            rules={{
              validate: (value) =>
                !value.trim() ||
                /^0\d{9}$/.test(value.trim()) ||
                'Số điện thoại phải bắt đầu bằng 0 và có đúng 10 chữ số'
            }}
            render={({ field }) => (
              <Input
                {...field}
                prefix={<PhoneOutlined className='text-slate-400' />}
                placeholder='Ví dụ: 0912345678'
                maxLength={10}
                autoComplete='off'
                status={errors.phone ? 'error' : undefined}
              />
            )}
          />
        </FormField>

        {!isEditing && (
          <FormField
            label='Mật khẩu ban đầu'
            required
            error={errors.password?.message}
            hint='Tối thiểu 6 ký tự. Mật khẩu được gửi qua email cho người dùng.'
            extra={passwordExtra}
          >
            <Controller
              control={control}
              name='password'
              rules={{
                validate: (value) => {
                  if (!value) return 'Vui lòng nhập mật khẩu ban đầu'
                  if (value.length < 6) return 'Mật khẩu phải có ít nhất 6 ký tự'
                  if (value.length > 72) return 'Mật khẩu tối đa 72 ký tự'
                  return true
                }
              }}
              render={({ field }) => (
                <Input.Password
                  {...field}
                  prefix={<LockOutlined className='text-slate-400' />}
                  placeholder='Tối thiểu 6 ký tự'
                  autoComplete='new-password'
                  status={errors.password ? 'error' : undefined}
                />
              )}
            />
          </FormField>
        )}
      </div>
    </div>
  )
}

export default AccountFields
