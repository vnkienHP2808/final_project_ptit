import {
  Alert,
  Button,
  Card,
  DataTable,
  Field,
  FilterBar,
  IconButton,
  Pagination,
  SearchInput,
  StateView,
  Tag,
  type DataColumn
} from '@/shared/design-system'
import type { Category } from '@/shared/types/category.type'
import { formatNumber } from '@/shared/utils/number.util'

interface CategoryTabProps {
  data: Category[]
  isLoading: boolean
  loadError: string | null
  canWrite: boolean
  search: string
  /** Trang hiện tại của hook, đếm từ 0 */
  page: number
  pageSize: number
  total: number
  onSearchChange: (value: string) => void
  /** Chữ ký của hook: trang đếm từ 1 và số dòng mỗi trang */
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
  const columns: DataColumn<Category>[] = [
    {
      key: 'name',
      title: 'Tên nhóm hàng',
      render: (category) => <span className='sb-table__primary'>{category.name}</span>
    },
    {
      key: 'maxDiscountRate',
      title: 'Trần chiết khấu',
      width: 160,
      align: 'center',
      render: (category) =>
        category.maxDiscountRate === null ? (
          <Tag>Không giới hạn</Tag>
        ) : (
          <Tag tone='info'>{formatNumber(Number(category.maxDiscountRate))}%</Tag>
        )
    },
    {
      key: 'productCount',
      title: 'Sản phẩm',
      width: 110,
      align: 'center',
      render: (category) => (
        <Tag tone={category.productCount > 0 ? 'warning' : undefined}>{category.productCount ?? 0}</Tag>
      )
    }
  ]

  if (canWrite) {
    columns.push({
      key: 'actions',
      title: 'Thao tác',
      width: 110,
      align: 'right',
      render: (category) => (
        <div className='flex justify-end gap-0.5'>
          <IconButton icon='edit' label='Sửa nhóm hàng' size='sm' onClick={() => onEdit(category)} />
          <IconButton
            icon='delete'
            label='Xóa nhóm hàng'
            size='sm'
            variant='danger-ghost'
            onClick={() => onDelete(category)}
          />
        </div>
      )
    })
  }

  return (
    <Card flush>
      <FilterBar resultLabel={`${total.toLocaleString('vi-VN')} nhóm hàng`}>
        <Field label='Tìm nhóm hàng' htmlFor='category-search' style={{ flex: '1 1 280px', maxWidth: 360 }}>
          <SearchInput
            id='category-search'
            value={search}
            onChange={onSearchChange}
            placeholder='Tìm theo tên nhóm hàng...'
          />
        </Field>
      </FilterBar>

      {loadError ? (
        <div className='p-4'>
          <Alert
            tone='danger'
            title='Không tải được danh sách nhóm hàng'
            actions={
              <Button size='sm' onClick={onReload}>
                Thử lại
              </Button>
            }
          >
            {loadError}
          </Alert>
        </div>
      ) : (
        <>
          <DataTable<Category>
            layout='fit'
            rowKey='id'
            columns={columns}
            rows={data}
            loading={isLoading}
            empty={
              search ? (
                <StateView compact kind='no-results' title='Không tìm thấy nhóm hàng phù hợp' />
              ) : (
                <StateView
                  compact
                  kind='empty'
                  title='Chưa có nhóm hàng nào được tạo'
                  actions={
                    canWrite && (
                      <Button size='sm' icon='plus' onClick={onCreate}>
                        Thêm nhóm hàng đầu tiên
                      </Button>
                    )
                  }
                />
              )
            }
          />
          {total > 0 && (
            <div className='border-border-subtle border-t px-[18px] py-3'>
              {/* Hook giữ trang đếm từ 0, Pagination đếm từ 1; đổi số dòng thì quay về trang đầu */}
              <Pagination
                page={page + 1}
                pageSize={pageSize}
                total={total}
                unit='nhóm hàng'
                onChange={(nextPage) => onPageChange(nextPage, pageSize)}
                onPageSizeChange={(nextSize) => onPageChange(1, nextSize)}
              />
            </div>
          )}
        </>
      )}
    </Card>
  )
}

export default CategoryTab
