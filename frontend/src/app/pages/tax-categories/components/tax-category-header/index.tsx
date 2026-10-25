import { Button, Flex, Typography } from 'antd'
import { PercentageOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons'

interface TaxCategoryHeaderProps {
  isLoading: boolean
  canWrite: boolean
  onReload: () => void
  onCreate: () => void
}

const TaxCategoryHeader = ({ isLoading, canWrite, onReload, onCreate }: TaxCategoryHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-500 text-2xl text-white shadow-lg shadow-blue-200'
      >
        <PercentageOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Mức thuế VAT
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Quản lý thuế suất theo từng khoảng thời gian hiệu lực và gán cho sản phẩm.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap>
      <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading}>
        Tải lại
      </Button>
      {canWrite && (
        <Button type='primary' icon={<PlusOutlined />} onClick={onCreate}>
          Thêm mức thuế
        </Button>
      )}
    </Flex>
  </div>
)

export default TaxCategoryHeader
