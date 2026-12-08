import type { ReactNode } from 'react'
import { AIMessage, Alert, Button, Icon } from '@/shared/design-system'
import type { ImportCard } from '../../hooks/use-assistant-import'

interface ImportCardViewProps {
  card: ImportCard
  onOpen: () => void
  onRetry: () => void
}

/**
 * Thẻ file đính kèm (Đợt 5, spec 2026-11-27-product-import §9): bong bóng tên file phía người dùng, dưới là kết quả đọc
 * và nút mở hộp thoại nhập của trang Sản phẩm.
 */
const ImportCardView = ({ card, onOpen, onRetry }: ImportCardViewProps) => {
  const open = (label: string) => (
    <Button size='sm' variant='primary' onClick={onOpen}>
      {label}
    </Button>
  )
  const columns = card.preview?.columns
  // như bảng ghép cột: trường bắt buộc chưa có cột
  const missing = columns
    ? columns.fields.filter((f) => f.required && columns.columns[f.key] === undefined).map((f) => f.label)
    : []

  let result: ReactNode
  if (card.status === 'reading') {
    result = (
      <Alert tone='info' title='Đang đọc file…'>
        Ảnh, PDF và file Word do AI đọc nên có thể mất tới 1 phút.
      </Alert>
    )
  } else if (card.status === 'error' || !card.preview) {
    result = (
      <Alert
        tone='danger'
        title='Chưa đọc được file'
        actions={
          <Button size='sm' onClick={onRetry}>
            Thử lại
          </Button>
        }
      >
        {card.error}
      </Alert>
    )
  } else if (card.imported && card.confirmFailed) {
    result = (
      <Alert tone='warning' title='Lần xác nhận trước bị lỗi' actions={open('Mở lại')}>
        Chưa chắc sản phẩm đã được tạo. Mở lại và bấm Xem trước để kiểm tra: sản phẩm đã tạo (nếu có) sẽ báo &quot;Đã có
        sản phẩm cùng tên&quot;.
      </Alert>
    )
  } else if (card.imported) {
    result = (
      <Alert tone='info' title='Đã xác nhận nhập file này' actions={open('Mở lại')}>
        Mở lại thì bấm Xem trước để đọc file lần nữa.
      </Alert>
    )
  } else if (missing.length > 0) {
    result = (
      <Alert tone='warning' title='Chưa nhận ra đủ cột' actions={open('Mở bảng xem trước')}>
        {`Thiếu cột: ${missing.join(', ')}. Mở bảng xem trước để chọn cột rồi bấm Xem trước.`}
      </Alert>
    )
  } else {
    const { productCount, variantCount, errorCount, extracted } = card.preview
    const caution = extracted ? ' AI đọc file nên có thể sai: kiểm tra trước khi xác nhận.' : ''
    result = (
      <Alert
        tone={errorCount > 0 ? 'warning' : 'success'}
        title={`Đã đọc ${productCount + errorCount} sản phẩm`}
        actions={open('Mở bảng xem trước')}
      >
        {`Hợp lệ ${productCount} sản phẩm (${variantCount} biến thể), lỗi ${errorCount} sản phẩm.${caution}`}
      </Alert>
    )
  }

  return (
    <>
      <AIMessage role='user' time={card.time}>
        <span className='inline-flex items-center gap-1.5'>
          <Icon name='paper-clip' size={14} />
          {card.fileName}
        </span>
      </AIMessage>
      {result}
    </>
  )
}

export default ImportCardView
