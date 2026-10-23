import { Button, Result } from 'antd'
import { useNavigate } from 'react-router-dom'

const ForbiddenPage = () => {
  const navigate = useNavigate()
  return (
    <Result
      status='403'
      title='Không có quyền truy cập'
      subTitle='Bạn không có quyền xem trang này. Liên hệ quản trị viên nếu cho rằng đây là nhầm lẫn'
      extra={
        <Button type='primary' onClick={() => navigate('/')}>
          Về trang chủ
        </Button>
      }
    />
  )
}
export default ForbiddenPage
