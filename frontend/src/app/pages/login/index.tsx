import { useEffect, useRef } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { Button, Field, Input, PasswordInput } from '@/shared/design-system'
import loginBg from '@/shared/design-system/assets/login-bg.jpg'
import lockupSrc from '@/shared/design-system/assets/smallbiz-lockup.png'
import markSrc from '@/shared/design-system/assets/smallbiz-mark.png'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import useThemeMode from '@/shared/hook/useThemeMode'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { LoginRequest } from '@/shared/types/auth.type'

const LoginPage = () => {
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting }
  } = useForm<LoginRequest>()
  const { login, isLogin } = useAuthenHook()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams] = useSearchParams()
  const { showSuccess, showInfo, showError } = useNotificationHook()
  const { mode } = useThemeMode()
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

  // Nút ở trạng thái loading thì bị khóa, nên không gửi hai lần trong lúc chờ API
  const onLogin = handleSubmit(async (values: LoginRequest) => {
    try {
      await login(values)
      showSuccess('Đăng nhập thành công')
      redirectToOrigin()
    } catch (error) {
      showError(getErrorMessage(error))
    }
  })

  // Đã đăng nhập mà mở lại /login thì đưa về trang chủ
  if (isLogin) return <Navigate to='/' replace />

  return (
    <div
      className='relative grid min-h-dvh w-full place-items-center px-4'
      style={{ backgroundImage: `url(${loginBg})`, backgroundSize: 'cover', backgroundPosition: 'center' }}
    >
      {/* Lớp phủ tối để thẻ đăng nhập nổi trên ảnh nền */}
      <div className='absolute inset-0' style={{ background: 'rgba(15,23,42,.55)' }} />

      <form
        onSubmit={onLogin}
        noValidate
        className='rounded-dialog bg-surface-card relative flex w-full max-w-[380px] flex-col gap-[18px] px-8 pt-8 pb-6 shadow-[var(--shadow-lg)]'
      >
        <div className='mb-1 flex flex-col items-center gap-2.5'>
          {mode === 'dark' ? (
            // Chữ của logo ghép là màu tối; trên nền tối dùng biểu tượng kèm chữ sáng
            <div className='flex items-center gap-3'>
              <img src={markSrc} alt='' className='h-12' />
              <span className='text-text-strong text-[22px] leading-[1.05] font-bold tracking-[-0.02em]'>
                SmallBiz
                <br />
                Manager
              </span>
            </div>
          ) : (
            <img src={lockupSrc} alt='SmallBiz Manager' className='h-14' />
          )}
          <p className='text-text-muted text-[13px]'>Hệ thống hỗ trợ quản lý doanh nghiệp</p>
        </div>

        <Field label='Tên đăng nhập' htmlFor='login-username' error={errors.username?.message}>
          <Input
            id='login-username'
            size='lg'
            icon='user'
            placeholder='admin'
            autoComplete='username'
            autoFocus
            error={!!errors.username}
            {...register('username', { required: 'Vui lòng nhập tên đăng nhập' })}
          />
        </Field>

        <Field label='Mật khẩu' htmlFor='login-password' error={errors.password?.message}>
          <PasswordInput
            id='login-password'
            size='lg'
            placeholder='••••••'
            error={!!errors.password}
            {...register('password', { required: 'Vui lòng nhập mật khẩu' })}
          />
        </Field>

        <Button variant='primary' size='lg' block type='submit' loading={isSubmitting}>
          Đăng nhập
        </Button>

        <Link to='/gioi-thieu' className='text-center text-[13px]'>Tìm hiểu về SmallBiz Manager</Link>
        <p className='text-text-muted text-center text-[11px]'>© {new Date().getFullYear()} SmallBiz</p>
      </form>
    </div>
  )
}
export default LoginPage
