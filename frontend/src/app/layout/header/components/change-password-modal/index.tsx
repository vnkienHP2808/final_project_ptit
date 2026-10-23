import { useState } from 'react'
import { Button, Flex, Input, Modal } from 'antd'
import { LockOutlined } from '@ant-design/icons'
import { Controller, useForm } from 'react-hook-form'
import authService from '@/shared/services/auth.service'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { ChangePasswordRequest } from '@/shared/types/auth.type'

interface ChangePasswordModalProps {
  open: boolean
  onClose: () => void
}

const ChangePasswordModal = ({ open, onClose }: ChangePasswordModalProps) => {
  const {
    control,
    handleSubmit,
    reset,
    formState: { errors }
  } = useForm<ChangePasswordRequest>()
  const { showSuccess, showError } = useNotificationHook()
  const [isSubmitting, setIsSubmitting] = useState(false)

  const closeModal = () => {
    reset()
    onClose()
  }

  const onChangePassword = handleSubmit(async (values: ChangePasswordRequest) => {
    try {
      setIsSubmitting(true)
      const response = await authService.changePassword(values)
      showSuccess(response.data.message)
      closeModal()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsSubmitting(false)
    }
  })

  return (
    <Modal title='Đổi mật khẩu' open={open} onCancel={closeModal} footer={null} destroyOnHidden width={380}>
      <form id='change-password-form' onSubmit={onChangePassword} noValidate className='flex flex-col gap-4 pt-2'>
        <Flex vertical gap={1}>
          <span className='text-sm'>Mật khẩu hiện tại</span>
          <Controller
            control={control}
            name='oldPassword'
            rules={{ required: 'Vui lòng nhập mật khẩu hiện tại' }}
            render={({ field }) => (
              <Input.Password
                size='large'
                placeholder='••••••'
                status={errors.oldPassword ? 'error' : undefined}
                prefix={<LockOutlined />}
                {...field}
              />
            )}
          />
          {errors.oldPassword && <span className='text-xs text-red-500'>{errors.oldPassword.message}</span>}
        </Flex>

        <Flex vertical gap={1}>
          <span className='text-sm'>Mật khẩu mới</span>
          <Controller
            control={control}
            name='newPassword'
            rules={{
              required: 'Vui lòng nhập mật khẩu mới',
              minLength: { value: 6, message: 'Mật khẩu mới tối thiểu 6 ký tự' }
            }}
            render={({ field }) => (
              <Input.Password
                size='large'
                placeholder='••••••'
                status={errors.newPassword ? 'error' : undefined}
                prefix={<LockOutlined />}
                {...field}
              />
            )}
          />
          {errors.newPassword && <span className='text-xs text-red-500'>{errors.newPassword.message}</span>}
        </Flex>

        <Flex vertical gap={1}>
          <span className='text-sm'>Nhập lại mật khẩu mới</span>
          <Controller
            control={control}
            name='confirmPassword'
            rules={{
              required: 'Vui lòng nhập lại mật khẩu mới',
              validate: (value, { newPassword }) => value === newPassword || 'Mật khẩu nhập lại không khớp'
            }}
            render={({ field }) => (
              <Input.Password
                size='large'
                placeholder='••••••'
                status={errors.confirmPassword ? 'error' : undefined}
                prefix={<LockOutlined />}
                {...field}
              />
            )}
          />
          {errors.confirmPassword && <span className='text-xs text-red-500'>{errors.confirmPassword.message}</span>}
        </Flex>

        <Button type='primary' htmlType='submit' block loading={isSubmitting}>
          Lưu
        </Button>
      </form>
    </Modal>
  )
}
export default ChangePasswordModal
