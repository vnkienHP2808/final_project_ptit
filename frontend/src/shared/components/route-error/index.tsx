import { isRouteErrorResponse, useNavigate, useRouteError } from 'react-router-dom'
import { Button, StateView } from '@/shared/design-system'
import { isChunkLoadError, reloadPage } from '@/shared/utils/chunk-error.util'

/**
 * Trang lỗi khi mở một trang, thay trang lỗi mặc định (tiếng Anh) của React Router. Tải chunk lỗi có thể do vừa có bản
 * build mới (tab cũ trỏ tới file đã xóa) hoặc chỉ do mạng chập chờn (trình duyệt còn nhớ lần tải hỏng): không khẳng định
 * là có bản mới; máy đang mất mạng thì báo mất kết nối.
 */
const RouteError = () => {
  const error = useRouteError()
  const navigate = useNavigate()
  const reload = (
    <Button variant='primary' onClick={() => reloadPage()}>
      Tải lại trang
    </Button>
  )
  return (
    <div className='flex min-h-[60vh] items-center justify-center px-4'>
      {isChunkLoadError(error) ? (
        <StateView
          kind='offline'
          title={navigator.onLine ? 'Chưa tải được trang' : 'Mất kết nối mạng'}
          description={
            navigator.onLine
              ? 'Có thể ứng dụng vừa có bản mới hoặc mạng vừa bị gián đoạn. Tải lại trang để tiếp tục, dữ liệu đã lưu không mất.'
              : 'Kết nối mạng lại rồi tải lại trang. Dữ liệu đã lưu không mất.'
          }
          actions={reload}
        />
      ) : (
        <StateView
          kind='error'
          title='Không mở được trang'
          description='Có lỗi khi mở trang này. Tải lại trang hoặc về trang chủ.'
          code={isRouteErrorResponse(error) ? String(error.status) : undefined}
          actions={
            <>
              {reload}
              <Button icon='home' onClick={() => navigate('/')}>
                Về trang chủ
              </Button>
            </>
          }
        />
      )}
    </div>
  )
}

export default RouteError
