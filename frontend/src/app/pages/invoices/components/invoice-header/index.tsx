import { Button, Flex, Typography } from 'antd'
import { ReloadOutlined, ShoppingCartOutlined, ThunderboltOutlined } from '@ant-design/icons'

interface InvoiceHeaderProps {
  isLoading: boolean
  onReload: () => void
  onOpenPos: () => void
}

const InvoiceHeader = ({ isLoading, onReload, onOpenPos }: InvoiceHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-sky-500 to-cyan-400 text-2xl text-white shadow-lg shadow-sky-200'
      >
        <ShoppingCartOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Bán hàng & hóa đơn
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Bán tại quầy bằng tiền mặt hoặc chuyển khoản QR, xem lại lịch sử và in hóa đơn.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap>
      <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading} aria-label='Tải lại dữ liệu' />
      <Button type='primary' icon={<ThunderboltOutlined />} onClick={onOpenPos}>
        Bán hàng
      </Button>
    </Flex>
  </div>
)

export default InvoiceHeader
