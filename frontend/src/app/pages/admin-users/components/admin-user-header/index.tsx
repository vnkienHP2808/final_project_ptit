import { Button, Flex, Tooltip, Typography } from 'antd'
import { ReloadOutlined, TeamOutlined, UserAddOutlined } from '@ant-design/icons'

interface AdminUserHeaderProps {
  isLoading: boolean
  onReload: () => void
  onCreate: () => void
}

const AdminUserHeader = ({ isLoading, onReload, onCreate }: AdminUserHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-500 text-2xl text-white shadow-lg shadow-blue-200'
      >
        <TeamOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Quản lý tài khoản
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Tạo tài khoản, gán vai trò và kiểm soát trạng thái đăng nhập của người dùng.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap>
      <Tooltip title='Tải lại dữ liệu'>
        <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading} aria-label='Tải lại dữ liệu' />
      </Tooltip>
      <Button type='primary' icon={<UserAddOutlined />} onClick={onCreate}>
        Thêm tài khoản
      </Button>
    </Flex>
  </div>
)

export default AdminUserHeader
