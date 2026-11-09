import { useNavigate } from 'react-router-dom'
import { Button, StateView } from '@/shared/design-system'

const NotFoundPage = () => {
  const navigate = useNavigate()
  return (
    <main className='bg-surface-app flex min-h-screen items-center justify-center px-4'>
      <StateView
        kind='no-results'
        title='Không tìm thấy trang'
        description='Trang bạn tìm không tồn tại hoặc đã bị di chuyển.'
        code='404'
        actions={
          <Button variant='primary' icon='home' onClick={() => navigate('/')}>
            Về trang chủ
          </Button>
        }
      />
    </main>
  )
}
export default NotFoundPage
