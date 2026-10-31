import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface EmployeeHeaderProps {
  isLoading: boolean
  onReload: () => void
  onCreate: () => void
}

const EmployeeHeader = ({ isLoading, onReload, onCreate }: EmployeeHeaderProps) => (
  <PageHeader
    title='Nhân viên'
    description='Quản lý hồ sơ nhân sự, hợp đồng và thông tin lương.'
    actions={
      <>
        <IconButton icon='reload' label='Tải lại' variant='secondary' loading={isLoading} onClick={onReload} />
        {/* Nút chính đặt cuối */}
        <Button variant='primary' icon='plus' onClick={onCreate}>
          Thêm nhân viên
        </Button>
      </>
    }
  />
)

export default EmployeeHeader
