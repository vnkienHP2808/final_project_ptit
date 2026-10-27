import { Button, Flex, Typography } from 'antd'
import { BankOutlined, ReloadOutlined } from '@ant-design/icons'

interface BankTransactionHeaderProps {
  isLoading: boolean
  onReload: () => void
}

const BankTransactionHeader = ({ isLoading, onReload }: BankTransactionHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-400 text-2xl text-white shadow-lg shadow-emerald-200'
      >
        <BankOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Đối soát giao dịch ngân hàng
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Theo dõi tiền về từ SePay, gán hóa đơn chuyển khoản và xử lý các giao dịch cần hoàn tiền.
        </Typography.Text>
      </div>
    </Flex>

    <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading} aria-label='Tải lại dữ liệu'>
      Tải lại
    </Button>
  </div>
)

export default BankTransactionHeader
