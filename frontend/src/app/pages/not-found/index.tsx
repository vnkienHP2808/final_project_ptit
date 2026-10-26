import { Button, Result } from 'antd'
import { Link } from 'react-router-dom'

const NotFoundPage = () => {
  return (
    <Result
      status='404'
      title='404'
      subTitle='Trang bạn tìm không tồn tại hoặc đã bị di chuyển.'
      extra={
        <Button type='primary'>
          <Link to='/'>Về trang chủ</Link>
        </Button>
      }
    />
  )
}
export default NotFoundPage
