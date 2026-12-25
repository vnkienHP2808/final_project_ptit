import { IconButton, PageHeader } from '@/shared/design-system'

interface BankTransactionHeaderProps {
  isLoading: boolean
  onReload: () => void
}

const BankTransactionHeader = ({ isLoading, onReload }: BankTransactionHeaderProps) => (
  <PageHeader
    title='Đối soát giao dịch ngân hàng'
    description='Theo dõi tiền về từ SePay, gán hóa đơn chuyển khoản và xử lý các giao dịch cần hoàn tiền.'
    actions={
      <IconButton icon='reload' label='Tải lại dữ liệu' variant='secondary' loading={isLoading} onClick={onReload} />
    }
  />
)

export default BankTransactionHeader
