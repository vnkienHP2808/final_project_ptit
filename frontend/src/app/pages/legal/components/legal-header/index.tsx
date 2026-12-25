import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface LegalHeaderProps {
  canWrite: boolean
  isLoading: boolean
  onReload: () => void
  onUpload: () => void
}

const LegalHeader = ({ canWrite, isLoading, onReload, onUpload }: LegalHeaderProps) => (
  <PageHeader
    title='Kho luật'
    description={
      canWrite
        ? 'Văn bản trợ lý thuế dùng để trả lời. Văn bản mới chỉ được dùng sau khi người duyệt công bố.'
        : 'Văn bản trợ lý thuế dùng để trả lời: còn hiệu lực hay đã bị thay, nội dung theo từng Điều, Khoản.'
    }
    actions={
      <>
        <IconButton icon='reload' label='Tải lại dữ liệu' variant='secondary' loading={isLoading} onClick={onReload} />
        {canWrite && (
          <Button variant='primary' icon='upload' onClick={onUpload}>
            Tải văn bản lên
          </Button>
        )}
      </>
    }
  />
)

export default LegalHeader
