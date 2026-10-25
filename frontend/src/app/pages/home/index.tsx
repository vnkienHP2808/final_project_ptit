import { Alert, Card } from 'antd'

const HomePage = () => {
  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <Card className='!shadow-sm'>
        <Alert
          type='info'
          showIcon
          message='Trang chủ đang được hoàn thiện'
          description='Chọn mục cần dùng ở menu bên trái.'
        />
      </Card>
    </div>
  )
}

export default HomePage
