import { Button, Flex, Typography } from 'antd'
import { AuditOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons'

interface StocktakeHeaderProps {
  isLoading: boolean
  onReload: () => void
  onCreate: () => void
}

const StocktakeHeader = ({ isLoading, onReload, onCreate }: StocktakeHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-400 text-2xl text-white shadow-lg shadow-emerald-200'
      >
        <AuditOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Kiểm kê kho
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Chốt tồn hệ thống, nhập số đếm thực tế và duyệt điều chỉnh chênh lệch theo từng biến thể.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap>
      <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading} aria-label='Tải lại dữ liệu' />
      <Button type='primary' icon={<PlusOutlined />} onClick={onCreate}>
        Tạo phiếu kiểm kê
      </Button>
    </Flex>
  </div>
)

export default StocktakeHeader
