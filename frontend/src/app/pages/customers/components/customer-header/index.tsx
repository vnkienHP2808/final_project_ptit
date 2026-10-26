import { Button, Flex, Typography } from 'antd'
import { ContactsOutlined, PlusOutlined, ReloadOutlined, SearchOutlined } from '@ant-design/icons'

interface CustomerHeaderProps {
  isLoading: boolean
  canWrite: boolean
  onReload: () => void
  onCreate: () => void
  onPosLookup: () => void
}

const CustomerHeader = ({ isLoading, canWrite, onReload, onCreate, onPosLookup }: CustomerHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-sky-600 to-blue-500 text-2xl text-white shadow-lg shadow-sky-200'
      >
        <ContactsOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Khách hàng
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Quản lý khách hàng theo nhóm, tích điểm và tra cứu nhanh khi bán hàng.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap>
      <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading} aria-label='Tải lại danh sách' />
      <Button icon={<SearchOutlined />} onClick={onPosLookup}>
        Tra cứu POS
      </Button>
      {canWrite && (
        <Button type='primary' icon={<PlusOutlined />} onClick={onCreate}>
          Thêm khách hàng
        </Button>
      )}
    </Flex>
  </div>
)

export default CustomerHeader
