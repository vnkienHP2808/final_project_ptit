import { Button, IconButton, PageHeader } from '@/shared/design-system'

export type ProductTabKey = 'products' | 'categories'

interface ProductHeaderProps {
  activeTab: ProductTabKey
  isLoading: boolean
  canWrite: boolean
  canPosLookup: boolean
  onReload: () => void
  onCreateProduct: () => void
  onCreateCategory: () => void
  onPosLookup: () => void
}

const ProductHeader = ({
  activeTab,
  isLoading,
  canWrite,
  canPosLookup,
  onReload,
  onCreateProduct,
  onCreateCategory,
  onPosLookup
}: ProductHeaderProps) => (
  <PageHeader
    title='Sản phẩm & biến thể'
    description='Quản lý sản phẩm, biến thể, nhóm hàng, tồn kho, hình ảnh và tra cứu nhanh theo barcode.'
    actions={
      <>
        <IconButton icon='reload' label='Tải lại dữ liệu' variant='secondary' loading={isLoading} onClick={onReload} />
        {activeTab === 'products' ? (
          <>
            {canPosLookup && (
              <Button icon='scan' onClick={onPosLookup}>
                Tra cứu POS
              </Button>
            )}
            {canWrite && (
              <Button variant='primary' icon='plus' onClick={onCreateProduct}>
                Thêm sản phẩm
              </Button>
            )}
          </>
        ) : (
          canWrite && (
            <Button variant='primary' icon='plus' onClick={onCreateCategory}>
              Thêm nhóm hàng
            </Button>
          )
        )}
      </>
    }
  />
)

export default ProductHeader
