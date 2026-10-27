import { Button, Flex, Input, Select, Tag, Typography } from 'antd'
import { SearchOutlined, UndoOutlined } from '@ant-design/icons'
import type { Category } from '@/shared/types/category.type'

interface ProductToolbarProps {
  search: string
  categoryId?: number
  categories: Category[]
  isCategoryLoading: boolean
  total: number
  onSearchChange: (value: string) => void
  onCategoryChange: (value?: number) => void
  onReset: () => void
}

const ProductToolbar = ({
  search,
  categoryId,
  categories,
  isCategoryLoading,
  total,
  onSearchChange,
  onCategoryChange,
  onReset
}: ProductToolbarProps) => (
  <div className='flex flex-wrap items-end justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm'>
    <Flex gap={12} wrap className='min-w-0 flex-1'>
      <div className='min-w-[240px] flex-1'>
        <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Tìm sản phẩm</Typography.Text>
        <Input
          allowClear
          value={search}
          onChange={(event) => onSearchChange(event.target.value)}
          prefix={<SearchOutlined className='text-slate-400' />}
          placeholder='Tìm theo tên sản phẩm...'
        />
      </div>

      <div className='w-full sm:w-60'>
        <Typography.Text className='mb-1.5 block text-xs font-medium text-slate-500'>Nhóm sản phẩm</Typography.Text>
        <Select<number | undefined>
          allowClear
          value={categoryId}
          onChange={onCategoryChange}
          loading={isCategoryLoading}
          placeholder='Tất cả nhóm'
          className='w-full'
          options={categories.map((category) => ({ value: category.id, label: category.name }))}
        />
      </div>
    </Flex>

    <Flex align='center' gap={8}>
      <Tag className='!mr-0' color='orange'>
        {total} sản phẩm
      </Tag>
      <Button icon={<UndoOutlined />} onClick={onReset} disabled={!search && !categoryId}>
        Xóa lọc
      </Button>
    </Flex>
  </div>
)

export default ProductToolbar
