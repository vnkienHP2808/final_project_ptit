import { Avatar, Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  DeleteOutlined,
  EditOutlined,
  EyeOutlined,
  PictureOutlined,
  PlusOutlined,
  UnorderedListOutlined
} from '@ant-design/icons'
import type { ProductSummary } from '@/shared/types/product.type'
import { formatStock, formatTaxRate, getStockTone } from '../../product.util'

interface ProductTableProps {
  data: ProductSummary[]
  isLoading: boolean
  canWrite: boolean
  loadingProductId: number | null
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onDetail: (product: ProductSummary) => void
  onEdit: (product: ProductSummary) => void
  onDelete: (product: ProductSummary) => void
}

const ProductTable = ({
  data,
  isLoading,
  canWrite,
  loadingProductId,
  page,
  pageSize,
  total,
  onPageChange,
  onCreate,
  onDetail,
  onEdit,
  onDelete
}: ProductTableProps) => {
  const columns: ColumnsType<ProductSummary> = [
    {
      title: 'Sản phẩm',
      key: 'name',
      render: (_, product) => (
        <Flex align='center' gap={12} className='min-w-0'>
          <Avatar
            shape='square'
            size={48}
            src={product.imageUrl || undefined}
            icon={<PictureOutlined />}
            className='shrink-0 !bg-slate-100 !text-slate-400'
          />
          <div className='min-w-0'>
            <Typography.Text strong className='text-slate-800'>
              {product.name}
            </Typography.Text>
            <div className='mt-0.5 line-clamp-2 max-w-[340px] text-xs text-slate-500'>
              {product.description || 'Chưa có mô tả'}
            </div>
            <div className='mt-1 text-xs text-slate-400'>Đơn vị: {product.unit}</div>
          </div>
        </Flex>
      )
    },
    {
      title: 'Nhóm',
      dataIndex: 'categoryName',
      key: 'categoryName',
      width: 150,
      render: (value: string | null | undefined) =>
        value ? <Tag color='orange'>{value}</Tag> : <span className='text-slate-400'>Chưa phân nhóm</span>
    },
    {
      title: 'VAT',
      key: 'tax',
      width: 130,
      render: (_, product) => (
        <div className='text-sm'>
          <div className='font-medium text-slate-700'>{formatTaxRate(product.taxRate)}</div>
          <div className='truncate text-xs text-slate-400'>{product.taxName || '—'}</div>
        </div>
      )
    },
    {
      title: 'Biến thể',
      key: 'variant',
      width: 100,
      align: 'center',
      render: (_, product) => (
        <span className='inline-flex min-w-[42px] justify-center rounded-lg bg-slate-100 px-2 py-1 text-sm font-medium text-slate-700'>
          {product.totalVariant ?? 0}
        </span>
      )
    },
    {
      title: 'Tồn kho',
      key: 'stock',
      width: 130,
      align: 'right',
      render: (_, product) => (
        <div className={`text-sm font-semibold ${getStockTone(product.totalQuantity)}`}>
          {formatStock(product.totalQuantity)}{' '}
          <span className='text-xs font-normal text-slate-400'>{product.unit}</span>
        </div>
      )
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 140,
      align: 'right',
      render: (_, product) => (
        <Flex justify='flex-end' gap={2}>
          <Tooltip title='Xem chi tiết'>
            <Button
              type='text'
              icon={<EyeOutlined />}
              loading={loadingProductId === product.productId}
              onClick={() => onDetail(product)}
              aria-label='Xem chi tiết sản phẩm'
            />
          </Tooltip>
          {canWrite && (
            <>
              <Tooltip title='Sửa sản phẩm'>
                <Button
                  type='text'
                  icon={<EditOutlined />}
                  loading={loadingProductId === product.productId}
                  onClick={() => onEdit(product)}
                  aria-label='Sửa sản phẩm'
                />
              </Tooltip>
              <Tooltip title='Xóa sản phẩm'>
                <Button
                  type='text'
                  danger
                  icon={<DeleteOutlined />}
                  onClick={() => onDelete(product)}
                  aria-label='Xóa sản phẩm'
                />
              </Tooltip>
            </>
          )}
        </Flex>
      )
    }
  ]

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <UnorderedListOutlined className='text-orange-500' />
          <span>Danh sách sản phẩm</span>
          <Tag className='!mr-0' color='orange'>
            {total}
          </Tag>
        </Flex>
      }
    >
      <Table<ProductSummary>
        rowKey='productId'
        columns={columns}
        dataSource={data}
        loading={isLoading}
        scroll={{ x: 860 }}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <Flex vertical gap={8} align='center'>
                  <span className='text-slate-500'>Chưa có sản phẩm nào</span>
                  {canWrite && (
                    <Button type='primary' ghost icon={<PlusOutlined />} onClick={onCreate}>
                      Thêm sản phẩm đầu tiên
                    </Button>
                  )}
                </Flex>
              }
            />
          )
        }}
        pagination={{
          current: page + 1,
          pageSize,
          total,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50],
          showTotal: (count, range) => `${range[0]}-${range[1]} trong ${count} sản phẩm`,
          onChange: onPageChange,
          className: '!mb-0 !mt-4'
        }}
      />
    </Card>
  )
}

export default ProductTable
