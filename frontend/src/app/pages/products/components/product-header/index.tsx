import { Button, IconButton, PageHeader } from '@/shared/design-system'

export type ProductTabKey = 'products' | 'categories'

interface ProductHeaderProps {
  activeTab: ProductTabKey
  isLoading: boolean
  canWrite: boolean
  onReload: () => void
  onCreateProduct: () => void
  onCreateCategory: () => void
  onImport: () => void
}

const ProductHeader = ({
  activeTab,
  isLoading,
  canWrite,
  onReload,
  onCreateProduct,
  onCreateCategory,
  onImport
}: ProductHeaderProps) => (
  <PageHeader
    title='Sản phẩm & biến thể'
    description='Quản lý sản phẩm, biến thể, nhóm hàng, tồn kho và hình ảnh.'
    actions={
      <>
        <IconButton icon='reload' label='Tải lại dữ liệu' variant='secondary' loading={isLoading} onClick={onReload} />
        {activeTab === 'products'
          ? canWrite && (
              <>
                <Button icon='upload' onClick={onImport}>
                  Nhập từ file
                </Button>
                <Button variant='primary' icon='plus' onClick={onCreateProduct}>
                  Thêm sản phẩm
                </Button>
              </>
            )
          : canWrite && (
              <Button variant='primary' icon='plus' onClick={onCreateCategory}>
                Thêm nhóm hàng
              </Button>
            )}
      </>
    }
  />
)

export default ProductHeader
