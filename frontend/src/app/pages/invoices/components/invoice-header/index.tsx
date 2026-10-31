import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface InvoiceHeaderProps {
  isLoading: boolean
  onReload: () => void
  /** Bỏ trống khi người dùng không có quyền bán hàng: ẩn nút mở POS */
  onOpenPos?: () => void
}

const InvoiceHeader = ({ isLoading, onReload, onOpenPos }: InvoiceHeaderProps) => (
  <PageHeader
    title='Bán hàng & hóa đơn'
    description='Bán tại quầy bằng tiền mặt hoặc chuyển khoản QR, xem lại lịch sử và in hóa đơn.'
    actions={
      <>
        <IconButton icon='reload' label='Tải lại dữ liệu' variant='secondary' loading={isLoading} onClick={onReload} />
        {onOpenPos && (
          <Button variant='primary' icon='thunderbolt' onClick={onOpenPos}>
            Bán hàng
          </Button>
        )}
      </>
    }
  />
)

export default InvoiceHeader
