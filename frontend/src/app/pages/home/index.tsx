import { Alert, Card } from 'antd'

const HomePage = () => {
  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-5'>
      <Card className='!shadow-sm'>
        <Alert
          type='info'
          showIcon
          message='Phân hệ đang được hoàn thiện'
          description='Chọn phân hệ khác ở menu bên trái để xem mô tả. Khi hoàn thiện, nội dung sẽ được hiển thị ngay tại đây.'
        />
      </Card>
    </div>
  )
}

export default HomePage
