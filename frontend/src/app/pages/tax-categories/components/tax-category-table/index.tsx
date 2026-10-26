import { Button, Card, Empty, Flex, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { DeleteOutlined, EditOutlined, PlusOutlined, TagsOutlined, UnorderedListOutlined } from '@ant-design/icons'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { formatTaxDate, formatTaxRate, getTaxCategoryStatus, TAX_CATEGORY_STATUS_META } from '../../tax-category.util'

interface TaxCategoryTableProps {
  data: TaxCategory[]
  isLoading: boolean
  canWrite: boolean
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number, size: number) => void
  onCreate: () => void
  onEdit: (category: TaxCategory) => void
  onAssign: (category: TaxCategory) => void
  onDelete: (category: TaxCategory) => void
}

const TaxCategoryTable = ({
  data,
  isLoading,
  canWrite,
  page,
  pageSize,
  total,
  onPageChange,
  onCreate,
  onEdit,
  onAssign,
  onDelete
}: TaxCategoryTableProps) => {
  const columns: ColumnsType<TaxCategory> = [
    {
      title: 'Tên mức thuế',
      key: 'name',
      render: (_, category) => (
        <div className='min-w-0'>
          <Typography.Text strong className='text-slate-800'>
            {category.name}
          </Typography.Text>
          <div className='mt-0.5 line-clamp-2 max-w-[320px] text-xs text-slate-500'>
            {category.description || 'Chưa có mô tả'}
          </div>
        </div>
      )
    },
    {
      title: 'Thuế suất',
      dataIndex: 'rate',
      key: 'rate',
      width: 120,
      align: 'center',
      render: (rate: number) => (
        <span className='inline-flex min-w-[62px] items-center justify-center rounded-xl bg-blue-50 px-3 py-1 text-base font-semibold text-blue-700 ring-1 ring-blue-100'>
          {formatTaxRate(rate)}%
        </span>
      )
    },
    {
      title: 'Khoảng hiệu lực',
      key: 'effective',
      width: 250,
      render: (_, category) => {
        const from = formatTaxDate(category.effectiveFrom)
        const to = formatTaxDate(category.effectiveTo)

        return (
          <Flex vertical gap={2} className='text-sm'>
            <span className='text-slate-700'>
              Từ <span className='font-medium'>{from}</span>
            </span>
            <span className='text-xs text-slate-500'>
              {to ? (
                <>
                  đến <span className='font-medium text-slate-600'>{to}</span>
                </>
              ) : (
                'Không giới hạn'
              )}
            </span>
          </Flex>
        )
      }
    },
    {
      title: 'Trạng thái',
      key: 'status',
      width: 160,
      render: (_, category) => {
        const status = getTaxCategoryStatus(category)
        const meta = TAX_CATEGORY_STATUS_META[status]
        return <Tag color={meta.color}>{meta.label}</Tag>
      }
    }
  ]

  if (canWrite) {
    columns.push({
      title: 'Thao tác',
      key: 'actions',
      width: 140,
      align: 'right',
      render: (_, category) => {
        const isActive = getTaxCategoryStatus(category) === 'ACTIVE'

        return (
          <Flex justify='flex-end' gap={2}>
            <Tooltip title='Sửa mức thuế'>
              <Button type='text' icon={<EditOutlined />} onClick={() => onEdit(category)} aria-label='Sửa mức thuế' />
            </Tooltip>
            <Tooltip
              title={isActive ? 'Gán mức thuế cho sản phẩm' : 'Chỉ gán được mức thuế đang hiệu lực trong hôm nay'}
            >
              <Button
                type='text'
                icon={<TagsOutlined />}
                disabled={!isActive}
                onClick={() => onAssign(category)}
                aria-label='Gán mức thuế cho sản phẩm'
              />
            </Tooltip>
            <Tooltip title='Xóa mức thuế'>
              <Button
                type='text'
                danger
                icon={<DeleteOutlined />}
                onClick={() => onDelete(category)}
                aria-label='Xóa mức thuế'
              />
            </Tooltip>
          </Flex>
        )
      }
    })
  }

  return (
    <Card
      className='!rounded-2xl !border-slate-200/80 !shadow-sm'
      title={
        <Flex align='center' gap={8}>
          <UnorderedListOutlined className='text-blue-600' />
          <span>Danh sách mức thuế</span>
          <Tag className='!mr-0' color='blue'>
            {total}
          </Tag>
        </Flex>
      }
    >
      <Table<TaxCategory>
        rowKey='id'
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
                  <span className='text-slate-500'>Chưa có mức thuế nào được tạo</span>
                  {canWrite && (
                    <Button type='primary' ghost icon={<PlusOutlined />} onClick={onCreate}>
                      Thêm mức thuế đầu tiên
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
          showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} mức thuế`,
          onChange: onPageChange,
          className: '!mb-0 !mt-4'
        }}
      />
    </Card>
  )
}

export default TaxCategoryTable
