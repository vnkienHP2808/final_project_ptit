import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface AdminUserHeaderProps {
  isLoading: boolean
  onReload: () => void
  onCreate: () => void
}

const AdminUserHeader = ({ isLoading, onReload, onCreate }: AdminUserHeaderProps) => (
  <PageHeader
    title='Quản lý tài khoản'
    description='Tạo tài khoản, gán vai trò và kiểm soát trạng thái đăng nhập của người dùng.'
    actions={
      <>
        <IconButton icon='reload' label='Tải lại dữ liệu' variant='secondary' loading={isLoading} onClick={onReload} />
        {/* Nút chính đặt cuối */}
        <Button variant='primary' icon='user-add' onClick={onCreate}>
          Thêm tài khoản
        </Button>
      </>
    }
  />
)

export default AdminUserHeader
