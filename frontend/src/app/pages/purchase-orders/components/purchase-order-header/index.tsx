import { Button, Flex, Typography } from 'antd'
import { InboxOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons'

interface PurchaseOrderHeaderProps {
  isLoading: boolean
  canWrite: boolean
  onReload: () => void
  onCreate: () => void
}

const PurchaseOrderHeader = ({ isLoading, canWrite, onReload, onCreate }: PurchaseOrderHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-emerald-600 to-teal-500 text-2xl text-white shadow-lg shadow-emerald-200'
      >
        <InboxOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Phiếu nhập hàng
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Lập phiếu nhập từ nhà cung cấp, lưu nháp trước khi chốt để tăng tồn kho và ghi công nợ.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap>
      <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading} aria-label='Tải lại danh sách' />
      {canWrite && (
        <Button type='primary' icon={<PlusOutlined />} onClick={onCreate}>
          Lập phiếu nhập
        </Button>
      )}
    </Flex>
  </div>
)

export default PurchaseOrderHeader
