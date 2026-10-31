import { useNavigate } from 'react-router-dom'
import { Button, StateView } from '@/shared/design-system'

const ForbiddenPage = () => {
  const navigate = useNavigate()
  return (
    <main className='bg-surface-app flex min-h-screen items-center justify-center px-4'>
      <StateView
        kind='permission'
        title='Không có quyền truy cập'
        description='Bạn không có quyền xem trang này. Liên hệ quản trị viên nếu cho rằng đây là nhầm lẫn'
        code='403'
        actions={
          <Button variant='primary' icon='home' onClick={() => navigate('/')}>
            Về trang chủ
          </Button>
        }
      />
    </main>
  )
}
export default ForbiddenPage
