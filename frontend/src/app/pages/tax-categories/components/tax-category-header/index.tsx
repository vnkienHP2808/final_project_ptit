import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface TaxCategoryHeaderProps {
  isLoading: boolean
  canWrite: boolean
  onReload: () => void
  onCreate: () => void
}

const TaxCategoryHeader = ({ isLoading, canWrite, onReload, onCreate }: TaxCategoryHeaderProps) => (
  <PageHeader
    title='Mức thuế VAT'
    description='Quản lý thuế suất theo từng khoảng thời gian hiệu lực và gán cho sản phẩm.'
    actions={
      <>
        <IconButton
          icon='reload'
          label='Tải lại danh sách'
          variant='secondary'
          loading={isLoading}
          onClick={onReload}
        />
        {/* Nút chính đặt cuối, chỉ người có quyền ghi mới thấy */}
        {canWrite && (
          <Button variant='primary' icon='plus' onClick={onCreate}>
            Thêm mức thuế
          </Button>
        )}
      </>
    }
  />
)

export default TaxCategoryHeader
