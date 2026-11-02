import type { ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button, Card, PageHeader, StateView, Tabs, type TabItem } from '@/shared/design-system'

type DetailStatus = 'loading' | 'ready' | 'not-found' | 'error'

interface DetailPageProps {
  status: DetailStatus
  /** Tên bản ghi (tiêu đề trang) */
  title: ReactNode
  /** Badge trạng thái cạnh tiêu đề */
  meta?: ReactNode
  /** Dòng mô tả ngắn dưới tiêu đề (mã, SKU…) */
  description?: ReactNode
  /** Nút ở đầu trang: Hỏi trợ lý, Sửa, Xóa, Duyệt… */
  actions?: ReactNode
  tabs?: TabItem[]
  tab?: string
  onTabChange?: (value: string) => void
  /** Cột phải 300 px: thẻ tóm tắt (tồn kho, tổng tiền…) */
  aside?: ReactNode
  /** Đường dẫn trang danh sách cho nút quay về ở trạng thái không tìm thấy */
  backTo: string
  backLabel: string
  notFoundTitle?: string
  errorMessage?: string
  onRetry?: () => void
  children?: ReactNode
}

/**
 * Khung trang chi tiết theo UI kit (ProductDetailScreen): PageHeader, tab tùy chọn,
 * nội dung chính bên trái và cột tóm tắt bên phải. Có sẵn trạng thái đang tải, không tìm thấy và lỗi.
 */
const DetailPage = ({
  status,
  title,
  meta,
  description,
  actions,
  tabs,
  tab,
  onTabChange,
  aside,
  backTo,
  backLabel,
  notFoundTitle = 'Không tìm thấy dữ liệu',
  errorMessage,
  onRetry,
  children
}: DetailPageProps) => {
  const navigate = useNavigate()

  if (status === 'loading') {
    return (
      <Card>
        <StateView kind='loading' title='Đang tải chi tiết…' />
      </Card>
    )
  }

  if (status === 'not-found') {
    return (
      <Card>
        <StateView
          kind='no-results'
          title={notFoundTitle}
          description='Bản ghi có thể đã bị xóa hoặc đường dẫn không đúng.'
          actions={
            <Button icon='left' onClick={() => navigate(backTo)}>
              {backLabel}
            </Button>
          }
        />
      </Card>
    )
  }

  if (status === 'error') {
    return (
      <Card>
        <StateView
          kind='error'
          description={errorMessage}
          actions={
            <>
              <Button icon='left' onClick={() => navigate(backTo)}>
                {backLabel}
              </Button>
              {onRetry && (
                <Button variant='primary' icon='reload' onClick={onRetry}>
                  Thử lại
                </Button>
              )}
            </>
          }
        />
      </Card>
    )
  }

  return (
    <div className='flex flex-col gap-[18px]'>
      <PageHeader title={title} meta={meta} description={description} actions={actions} />
      {tabs && tab !== undefined && <Tabs tabs={tabs} value={tab} onChange={onTabChange} />}
      <div className={'app-detail-grid grid min-w-0 items-start gap-4' + (aside ? ' app-detail-grid--aside' : '')}>
        <div className='flex min-w-0 flex-col gap-4'>{children}</div>
        {aside && <div className='flex min-w-0 flex-col gap-4'>{aside}</div>}
      </div>
    </div>
  )
}

export type { DetailPageProps, DetailStatus }
export default DetailPage
