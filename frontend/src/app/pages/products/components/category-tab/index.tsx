import { Alert, Button, Card, Empty, Flex, Input, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { DeleteOutlined, EditOutlined, FolderOutlined, PlusOutlined, SearchOutlined } from '@ant-design/icons'
import type { Category } from '@/shared/types/category.type'
import { formatNumber } from '@/shared/utils/number.util'

interface CategoryTabProps {
  data: Category[]
  isLoading: boolean
  loadError: string | null
  canWrite: boolean
  search: string
  page: number
  pageSize: number
  total: number
  onSearchChange: (value: string) => void
  onPageChange: (page: number, size: number) => void
  onReload: () => void
  onCreate: () => void
  onEdit: (category: Category) => void
  onDelete: (category: Category) => void
}

const CategoryTab = ({
  data,
  isLoading,
  loadError,
  canWrite,
  search,
  page,
  pageSize,
  total,
  onSearchChange,
  onPageChange,
  onReload,
  onCreate,
  onEdit,
  onDelete
}: CategoryTabProps) => {
  const columns: ColumnsType<Category> = [
    {
      title: 'Tên nhóm hàng',
      dataIndex: 'name',
      key: 'name',
      render: (name: string) => <Typography.Text strong>{name}</Typography.Text>
    },
    {
      title: 'Trần chiết khấu',
      dataIndex: 'maxDiscountRate',
      key: 'maxDiscountRate',
      width: 160,
      align: 'center',
      render: (rate: number | null) =>
        rate === null ? <Tag>Không giới hạn</Tag> : <Tag color='blue'>{formatNumber(Number(rate))}%</Tag>
    },
    {
      title: 'Sản phẩm',
      dataIndex: 'productCount',
      key: 'productCount',
      width: 110,
      align: 'center',
      render: (count: number) => <Tag color={count > 0 ? 'orange' : 'default'}>{count ?? 0}</Tag>
    }
  ]

  if (canWrite) {
    columns.push({
      title: 'Thao tác',
      key: 'actions',
      width: 110,
      align: 'right',
      render: (_, category) => (
        <Flex justify='flex-end' gap={2}>
          <Tooltip title='Sửa nhóm hàng'>
            <Button
              type='text'
              icon={<EditOutlined />}
              onClick={() => onEdit(category)}
              aria-label='Sửa nhóm hàng'
            />
          </Tooltip>
          <Tooltip title='Xóa nhóm hàng'>
            <Button
              type='text'
              danger
              icon={<DeleteOutlined />}
              onClick={() => onDelete(category)}
              aria-label='Xóa nhóm hàng'
            />
          </Tooltip>
        </Flex>
      )
    })
  }

  return (
    <div className='flex flex-col gap-4'>
      <div className='flex flex-wrap items-end justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm'>
        <div className='min-w-[240px] flex-1'>
          <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>
            Tìm nhóm hàng
          </Typography.Text>
          <Input
            allowClear
            value={search}
            onChange={(event) => onSearchChange(event.target.value)}
            prefix={<SearchOutlined className='text-slate-400' />}
            placeholder='Tìm theo tên nhóm hàng...'
          />
        </div>
        <Tag className='!mr-0' color='orange'>
          {total} nhóm hàng
        </Tag>
      </div>

      {loadError ? (
        <Alert
          type='error'
          showIcon
          message='Không tải được danh sách nhóm hàng'
          description={loadError}
          action={
            <Button size='small' onClick={onReload}>
              Thử lại
            </Button>
          }
        />
      ) : (
        <Card
          className='!rounded-2xl !border-slate-200/80 !shadow-sm'
          title={
            <Flex align='center' gap={8}>
              <FolderOutlined className='text-orange-500' />
              <span>Danh sách nhóm hàng</span>
            </Flex>
          }
        >
          <Table<Category>
            rowKey='id'
            columns={columns}
            dataSource={data}
            loading={isLoading}
            scroll={{ x: 620 }}
            locale={{
              emptyText: (
                <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description={
                    <Flex vertical gap={8} align='center'>
                      <span className='text-slate-500'>
                        {search ? 'Không tìm thấy nhóm hàng phù hợp' : 'Chưa có nhóm hàng nào được tạo'}
                      </span>
                      {canWrite && !search && (
                        <Button type='primary' ghost icon={<PlusOutlined />} onClick={onCreate}>
                          Thêm nhóm hàng đầu tiên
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
              showTotal: (count, range) => `${range[0]}–${range[1]} trong ${count} nhóm hàng`,
              onChange: onPageChange,
              className: '!mb-0 !mt-4'
            }}
          />
        </Card>
      )}
    </div>
  )
}

export default CategoryTab
