import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import { Button, Field, Icon, IconButton, Input, PasswordInput } from '@/shared/design-system'
import { FormSection } from '../form-layout'
import type { AdminUserFormValues } from '../../admin-user-form.type'

interface AccountFieldsProps {
  control: Control<AdminUserFormValues>
  errors: FieldErrors<AdminUserFormValues>
  isEditing: boolean
  onGeneratePassword: () => void
  onCopyPassword: () => void
}

const AccountFields = ({ control, errors, isEditing, onGeneratePassword, onCopyPassword }: AccountFieldsProps) => (
  <FormSection
    icon={<Icon name='idcard' size={16} />}
    title='Thông tin tài khoản'
    description='Họ tên hiển thị và thông tin liên hệ của người dùng.'
  >
    <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
      <Field
        label='Họ và tên'
        htmlFor='admin-user-fullname'
        required
        error={errors.fullname?.message}
        className='sm:col-span-2'
      >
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
              id='admin-user-fullname'
              icon='user'
              placeholder='Ví dụ: Nguyễn Văn An'
              maxLength={255}
              autoComplete='off'
              data-autofocus
              error={!!errors.fullname}
            />
          )}
        />
      </Field>

      {!isEditing && (
        <>
          <Field
            label='Tên đăng nhập'
            htmlFor='admin-user-username'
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
                  id='admin-user-username'
                  icon='idcard'
                  placeholder='Ví dụ: nvan'
                  maxLength={50}
                  autoComplete='off'
                  error={!!errors.username}
                />
              )}
            />
          </Field>

          <Field
            label='Email'
            htmlFor='admin-user-email'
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
                  id='admin-user-email'
                  icon='mail'
                  placeholder='Ví dụ: nvan@congty.vn'
                  maxLength={100}
                  autoComplete='off'
                  error={!!errors.email}
                />
              )}
            />
          </Field>
        </>
      )}

      <Field
        label='Số điện thoại'
        htmlFor='admin-user-phone'
        error={errors.phone?.message}
        hint={isEditing ? 'Để trống để giữ nguyên số điện thoại hiện tại.' : 'Không bắt buộc.'}
      >
        <Controller
          control={control}
          name='phone'
          rules={{
            validate: (value) =>
              !value.trim() || /^0\d{9}$/.test(value.trim()) || 'Số điện thoại phải bắt đầu bằng 0 và có đúng 10 chữ số'
          }}
          render={({ field }) => (
            <Input
              {...field}
              id='admin-user-phone'
              icon='phone'
              placeholder='Ví dụ: 0912345678'
              maxLength={10}
              inputMode='tel'
              autoComplete='off'
              error={!!errors.phone}
            />
          )}
        />
      </Field>

      {!isEditing && (
        <Field
          label='Mật khẩu ban đầu'
          htmlFor='admin-user-password'
          required
          error={errors.password?.message}
          hint='Tối thiểu 6 ký tự. Mật khẩu được gửi qua email cho người dùng.'
        >
          {/* Hai nút phụ cho mật khẩu (phần "extra" cạnh nhãn ở bản cũ); đặt trên ô để câu lỗi nằm ngay dưới ô */}
          <div className='-mt-1 flex items-center justify-end gap-1'>
            <Button variant='link' size='sm' icon='reload' onClick={onGeneratePassword}>
              Tạo mật khẩu
            </Button>
            <IconButton icon='copy' label='Sao chép mật khẩu' size='sm' onClick={onCopyPassword} />
          </div>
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
              <PasswordInput
                {...field}
                id='admin-user-password'
                placeholder='Tối thiểu 6 ký tự'
                autoComplete='new-password'
                error={!!errors.password}
              />
            )}
          />
        </Field>
      )}
    </div>
  </FormSection>
)

export default AccountFields
