import { Button, Flex, Typography } from 'antd'
import { PlusOutlined, ReloadOutlined, ScanOutlined, ShoppingOutlined } from '@ant-design/icons'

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
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-orange-500 to-amber-400 text-2xl text-white shadow-lg shadow-orange-200'
      >
        <ShoppingOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Sản phẩm & biến thể
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Quản lý sản phẩm, biến thể, nhóm hàng, tồn kho, hình ảnh và tra cứu nhanh theo barcode.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap>
      <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading} aria-label='Tải lại dữ liệu' />
      {activeTab === 'products' ? (
        <>
          {canPosLookup && (
            <Button icon={<ScanOutlined />} onClick={onPosLookup}>
              Tra cứu POS
            </Button>
          )}
          {canWrite && (
            <Button type='primary' icon={<PlusOutlined />} onClick={onCreateProduct}>
              Thêm sản phẩm
            </Button>
          )}
        </>
      ) : (
        canWrite && (
          <Button type='primary' icon={<PlusOutlined />} onClick={onCreateCategory}>
            Thêm nhóm hàng
          </Button>
        )
      )}
    </Flex>
  </div>
)

export default ProductHeader
