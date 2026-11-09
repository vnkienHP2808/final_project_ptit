import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface PurchaseOrderHeaderProps {
  isLoading: boolean
  canWrite: boolean
  onReload: () => void
  onCreate: () => void
}

const PurchaseOrderHeader = ({ isLoading, canWrite, onReload, onCreate }: PurchaseOrderHeaderProps) => (
  <PageHeader
    title='Phiếu nhập hàng'
    description='Lập phiếu nhập từ nhà cung cấp, lưu nháp trước khi chốt để tăng tồn kho và ghi công nợ.'
    actions={
      <>
        <IconButton
          icon='reload'
          label='Tải lại danh sách'
          variant='secondary'
          loading={isLoading}
          onClick={onReload}
        />
        {canWrite && (
          <Button variant='primary' icon='plus' onClick={onCreate}>
            Lập phiếu nhập
          </Button>
        )}
      </>
    }
  />
)

export default PurchaseOrderHeader
