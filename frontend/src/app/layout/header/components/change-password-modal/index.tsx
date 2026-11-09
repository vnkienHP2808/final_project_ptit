import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate } from 'react-router-dom'
import { Button, Dialog, Field, PasswordInput } from '@/shared/design-system'
import authService from '@/shared/services/auth.service'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { ChangePasswordRequest } from '@/shared/types/auth.type'

interface ChangePasswordModalProps {
  open: boolean
  onClose: () => void
}

const ChangePasswordModal = ({ open, onClose }: ChangePasswordModalProps) => {
  const navigate = useNavigate()
  const { clearSession } = useAuthenHook()
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting }
  } = useForm<ChangePasswordRequest>()
  const { showSuccess, showError } = useNotificationHook()
  // Đổi xong phải đăng nhập lại: hiện hộp thông báo không tự đóng được
  const [mustRelogin, setMustRelogin] = useState(false)

  const closeModal = () => {
    reset()
    onClose()
  }

  const onChangePassword = handleSubmit(async (values: ChangePasswordRequest) => {
    try {
      const response = await authService.changePassword(values)
      closeModal()
      showSuccess(response.data.message)
      setMustRelogin(true)
    } catch (error) {
      showError(getErrorMessage(error))
    }
  })

  const relogin = () => {
    navigate('/login', { replace: true })
    clearSession()
  }

  return (
    <>
      <Dialog
        open={open}
        size='sm'
        title='Đổi mật khẩu'
        onClose={isSubmitting ? undefined : closeModal}
        footer={
          <>
            <Button variant='secondary' onClick={closeModal} disabled={isSubmitting}>
              Hủy
            </Button>
            <Button variant='primary' type='submit' form='change-password-form' loading={isSubmitting}>
              Lưu
            </Button>
          </>
        }
      >
        <form id='change-password-form' onSubmit={onChangePassword} noValidate className='flex flex-col gap-4'>
          <Field label='Mật khẩu hiện tại' htmlFor='cp-old' required error={errors.oldPassword?.message}>
            <PasswordInput
              id='cp-old'
              placeholder='••••••'
              error={!!errors.oldPassword}
              {...register('oldPassword', { required: 'Vui lòng nhập mật khẩu hiện tại' })}
            />
          </Field>
          <Field label='Mật khẩu mới' htmlFor='cp-new' required error={errors.newPassword?.message}>
            <PasswordInput
              id='cp-new'
              placeholder='••••••'
              autoComplete='new-password'
              error={!!errors.newPassword}
              {...register('newPassword', {
                required: 'Vui lòng nhập mật khẩu mới',
                minLength: { value: 6, message: 'Mật khẩu mới tối thiểu 6 ký tự' }
              })}
            />
          </Field>
          <Field label='Nhập lại mật khẩu mới' htmlFor='cp-confirm' required error={errors.confirmPassword?.message}>
            <PasswordInput
              id='cp-confirm'
              placeholder='••••••'
              autoComplete='new-password'
              error={!!errors.confirmPassword}
              {...register('confirmPassword', {
                required: 'Vui lòng nhập lại mật khẩu mới',
                validate: (value, { newPassword }) => value === newPassword || 'Mật khẩu nhập lại không khớp'
              })}
            />
          </Field>
        </form>
      </Dialog>

      <Dialog
        open={mustRelogin}
        size='sm'
        icon='check-circle'
        title='Đổi mật khẩu thành công'
        description='Bạn sẽ được đăng xuất và cần đăng nhập lại bằng mật khẩu mới.'
        footer={
          <Button variant='primary' onClick={relogin}>
            Đăng nhập lại
          </Button>
        }
      />
    </>
  )
}
export default ChangePasswordModal
