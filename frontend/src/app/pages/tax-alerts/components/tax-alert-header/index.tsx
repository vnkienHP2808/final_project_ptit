import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface TaxAlertHeaderProps {
  isLoading: boolean
  isScanning: boolean
  onReload: () => void
  onScan: () => void
}

const TaxAlertHeader = ({ isLoading, isScanning, onReload, onScan }: TaxAlertHeaderProps) => (
  <PageHeader
    title='Cảnh báo thuế'
    description='Sản phẩm có mức thuế GTGT lệch luật cố định hoặc văn bản luật; xác nhận để đổi loại thuế của sản phẩm.'
    actions={
      <>
        <IconButton
          icon='reload'
          label='Tải lại danh sách'
          variant='secondary'
          loading={isLoading}
          onClick={onReload}
        />
        <Button variant='ai' icon='scan' loading={isScanning} onClick={onScan}>
          {isScanning ? 'Đang quét…' : 'Quét ngay'}
        </Button>
      </>
    }
  />
)

export default TaxAlertHeader
