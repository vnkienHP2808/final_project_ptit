import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface CustomerHeaderProps {
  isLoading: boolean
  canWrite: boolean
  onReload: () => void
  onCreate: () => void
  onPosLookup: () => void
}

const CustomerHeader = ({ isLoading, canWrite, onReload, onCreate, onPosLookup }: CustomerHeaderProps) => (
  <PageHeader
    title='Khách hàng'
    description='Quản lý khách hàng theo nhóm, tích điểm và tra cứu nhanh khi bán hàng.'
    actions={
      <>
        <IconButton
          icon='reload'
          label='Tải lại danh sách'
          variant='secondary'
          loading={isLoading}
          onClick={onReload}
        />
        <Button icon='search' onClick={onPosLookup}>
          Tra cứu POS
        </Button>
        {/* Nút chính đặt cuối, chỉ người có quyền ghi mới thấy */}
        {canWrite && (
          <Button variant='primary' icon='plus' onClick={onCreate}>
            Thêm khách hàng
          </Button>
        )}
      </>
    }
  />
)

export default CustomerHeader
