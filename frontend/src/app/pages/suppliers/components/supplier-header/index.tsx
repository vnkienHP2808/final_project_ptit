import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface SupplierHeaderProps {
  isLoading: boolean
  canWrite: boolean
  onReload: () => void
  onCreate: () => void
}

const SupplierHeader = ({ isLoading, canWrite, onReload, onCreate }: SupplierHeaderProps) => (
  <PageHeader
    title='Nhà cung cấp & công nợ'
    description='Quản lý nhà cung cấp, lịch sử phiếu nhập, phiếu chi và công nợ phải trả.'
    actions={
      <>
        <IconButton icon='reload' label='Tải lại dữ liệu' variant='secondary' loading={isLoading} onClick={onReload} />
        {/* Nút chính đặt cuối, chỉ người có quyền ghi mới thấy */}
        {canWrite && (
          <Button variant='primary' icon='plus' onClick={onCreate}>
            Thêm nhà cung cấp
          </Button>
        )}
      </>
    }
  />
)

export default SupplierHeader
