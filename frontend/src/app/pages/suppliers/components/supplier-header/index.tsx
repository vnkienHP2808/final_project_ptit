import { Button, Flex, Typography } from 'antd'
import { PlusOutlined, ReloadOutlined, ShopOutlined } from '@ant-design/icons'

interface SupplierHeaderProps {
  isLoading: boolean
  canWrite: boolean
  onReload: () => void
  onCreate: () => void
}

const SupplierHeader = ({ isLoading, canWrite, onReload, onCreate }: SupplierHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-emerald-600 to-teal-500 text-2xl text-white shadow-lg shadow-emerald-200'
      >
        <ShopOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Nhà cung cấp & công nợ
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Quản lý nhà cung cấp, lịch sử phiếu nhập, phiếu chi và công nợ phải trả.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap>
      <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading} aria-label='Tải lại dữ liệu' />
      {canWrite && (
        <Button type='primary' icon={<PlusOutlined />} onClick={onCreate}>
          Thêm nhà cung cấp
        </Button>
      )}
    </Flex>
  </div>
)

export default SupplierHeader
