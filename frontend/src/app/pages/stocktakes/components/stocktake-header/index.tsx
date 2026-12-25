import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface StocktakeHeaderProps {
  isLoading: boolean
  onReload: () => void
  onCreate: () => void
}

const StocktakeHeader = ({ isLoading, onReload, onCreate }: StocktakeHeaderProps) => (
  <PageHeader
    title='Kiểm kê kho'
    description='Chốt tồn hệ thống, nhập số đếm thực tế và duyệt điều chỉnh chênh lệch theo từng biến thể.'
    actions={
      <>
        <IconButton icon='reload' label='Tải lại dữ liệu' variant='secondary' loading={isLoading} onClick={onReload} />
        {/* Nút chính đặt cuối */}
        <Button variant='primary' icon='plus' onClick={onCreate}>
          Tạo phiếu kiểm kê
        </Button>
      </>
    }
  />
)

export default StocktakeHeader
