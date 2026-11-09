import { Alert, Button, Skeleton } from '@/shared/design-system'

interface BlockLoadingProps {
  /** Tên đọc cho trình đọc màn hình, vd. "Đang tải doanh thu" */
  label: string
  lines?: number
}

// Khung xương trong lúc một khối đang tải lần đầu
const BlockLoading = ({ label, lines = 4 }: BlockLoadingProps) => (
  <div role='status' aria-label={label} aria-busy='true'>
    <Skeleton lines={lines} height={14} gap={12} />
  </div>
)

interface BlockErrorProps {
  title: string
  message: string
  onRetry: () => void
}

// Lỗi riêng của một khối, các khối khác vẫn hiện số liệu
const BlockError = ({ title, message, onRetry }: BlockErrorProps) => (
  <Alert
    tone='danger'
    title={title}
    actions={
      <Button size='sm' icon='reload' onClick={onRetry}>
        Thử lại
      </Button>
    }
  >
    {message}
  </Alert>
)

export type { BlockErrorProps, BlockLoadingProps }
export { BlockError, BlockLoading }
