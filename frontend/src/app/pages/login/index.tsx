import { useEffect, useRef, useState } from 'react'
import { Button, Card, Flex, Input, Typography } from 'antd'
import { LockOutlined, UserOutlined } from '@ant-design/icons'
import { Controller, useForm } from 'react-hook-form'
import { Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { LoginRequest } from '@/shared/types/auth.type'
import loginBg from '@/assets/images/login-bg.jpg'

const LoginPage = () => {
  const {
    control,
    handleSubmit,
    formState: { errors }
  } = useForm<LoginRequest>()
  const { login, isLogin } = useAuthenHook()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams] = useSearchParams()
  const { showSuccess, showInfo, showError } = useNotificationHook()
  const [isSubmitting, setIsSubmitting] = useState(false)
  const didNotifyExpired = useRef(false)

  // Interceptor đưa về đây kèm ?expired=1 khi phiên hết hạn — báo một lần rồi dọn URL
  useEffect(() => {
    if (searchParams.get('expired') !== '1' || didNotifyExpired.current) return
    didNotifyExpired.current = true
    showInfo('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.')
    navigate('/login', { replace: true })
  }, [searchParams, navigate, showInfo])

  // state.from do ProtectedRoute lưu khi đá người dùng qua trang đăng nhập
  const redirectToOrigin = () => {
    const redirect = (location.state as { from?: { pathname: string } } | null)?.from?.pathname ?? '/'
    navigate(redirect, { replace: true })
  }

  const onLogin = handleSubmit(async (values: LoginRequest) => {
    try {
      setIsSubmitting(true)
      await login(values)
      showSuccess('Đăng nhập thành công')
      redirectToOrigin()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setIsSubmitting(false)
    }
  })

  // Đã đăng nhập mà mở lại /login thì đưa về trang chủ
  if (isLogin) return <Navigate to='/' replace />

  return (
    <div
      className='min-h-dvh w-full flex items-center justify-center px-4 md:px-0'
      style={{
        backgroundImage: `url(${loginBg})`,
        backgroundSize: 'cover',
        backgroundPosition: 'center',
        backgroundRepeat: 'no-repeat'
      }}
    >
      {/* Overlay tối nhẹ để chữ dễ đọc trên ảnh nền */}
      <div className='absolute inset-0 bg-black/40' />

      <Card
        className='relative z-10 w-full max-w-sm bg-white/90 backdrop-blur-md border border-white/40 rounded-3xl shadow-2xl p-8 md:p-12'
        bodyStyle={{ padding: 0 }}
      >
        <div className='px-6 pt-6 text-center'>
          <Flex align='center' justify='center' className='mb-4'>
            <Typography.Title level={2} className='text-slate-900 font-bold tracking-tight'>
              SmallBiz Manager
            </Typography.Title>
          </Flex>
          <Typography.Text type='secondary' className='text-sm text-slate-600'>
            Hệ thống hỗ trợ quản lý doanh nghiệp
          </Typography.Text>
        </div>

        <div className='px-6 pb-8'>
          <form onSubmit={onLogin} noValidate className='flex flex-col gap-5'>
            <label className='flex flex-col gap-2'>
              <span className='text-sm font-medium text-slate-700'>Tên đăng nhập</span>
              <Controller
                control={control}
                name='username'
                rules={{ required: 'Vui lòng nhập tên đăng nhập' }}
                render={({ field }) => (
                  <Input
                    size='large'
                    placeholder='admin'
                    autoFocus
                    status={errors.username ? 'error' : undefined}
                    prefix={<UserOutlined />}
                    className='text-slate-900 placeholder:text-slate-400'
                    {...field}
                  />
                )}
              />
              {errors.username && (
                <span className='text-xs text-red-500 font-medium'>{errors.username.message}</span>
              )}
            </label>

            <label className='flex flex-col gap-2'>
              <span className='text-sm font-medium text-slate-700'>Mật khẩu</span>
              <Controller
                control={control}
                name='password'
                rules={{ required: 'Vui lòng nhập mật khẩu' }}
                render={({ field }) => (
                  <Input.Password
                    size='large'
                    placeholder='••••••'
                    status={errors.password ? 'error' : undefined}
                    prefix={<LockOutlined />}
                    className='text-slate-900 placeholder:text-slate-400'
                    {...field}
                  />
                )}
              />
              {errors.password && (
                <span className='text-xs text-red-500 font-medium'>{errors.password.message}</span>
              )}
            </label>

            {/* loading của Button đã kèm disabled, chống double-submit */}
            <Button
              type='primary'
              htmlType='submit'
              size='large'
              block
              loading={isSubmitting}
              className='text-slate-900 font-semibold'
            >
              Đăng nhập
            </Button>
          </form>
        </div>

        <div className='px-6 pb-6 text-center border-t border-slate-200/40'>
          <Typography.Text type='secondary' className='text-xs text-slate-500'>
            © {new Date().getFullYear()} SmallBiz
          </Typography.Text>
        </div>
      </Card>
    </div>
  )
}
export default LoginPage
