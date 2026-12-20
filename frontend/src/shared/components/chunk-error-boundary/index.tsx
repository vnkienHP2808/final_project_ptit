import { Component, type ReactNode } from 'react'
import { Button, Dialog } from '@/shared/design-system'
import { isChunkLoadError, reloadPage } from '@/shared/utils/chunk-error.util'

interface Props {
  children: ReactNode
  onClose: () => void
}

/**
 * Hộp thoại tải lười lỗi (vừa có bản mới hoặc mạng chập chờn, như RouteError) thì báo trong hộp thoại; lỗi khác ném tiếp
 * cho trang lỗi của router
 */
class ChunkErrorBoundary extends Component<Props, { error: unknown }> {
  state = { error: null as unknown }

  static getDerivedStateFromError(error: unknown) {
    return { error }
  }

  render() {
    const { error } = this.state
    if (error === null) return this.props.children
    if (!isChunkLoadError(error)) throw error
    return (
      <Dialog
        open
        size='sm'
        tone='warning'
        icon='info-circle'
        title={navigator.onLine ? 'Chưa mở được hộp thoại' : 'Mất kết nối mạng'}
        description={
          navigator.onLine
            ? 'Có thể ứng dụng vừa có bản mới hoặc mạng vừa bị gián đoạn. Tải lại trang để mở lại, dữ liệu đã lưu không mất.'
            : 'Kết nối mạng lại rồi tải lại trang để mở hộp thoại này.'
        }
        onClose={this.props.onClose}
        footer={
          <Button variant='primary' onClick={() => reloadPage()}>
            Tải lại trang
          </Button>
        }
      />
    )
  }
}

export default ChunkErrorBoundary
