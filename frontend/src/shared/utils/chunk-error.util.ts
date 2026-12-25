// Bản build mới đổi tên các file chunk; tab cũ còn mở mà tải trang hay hộp thoại lười thì trình duyệt báo không tải được
// module (Chrome, Firefox, Safari mỗi nơi một câu; Vite báo khi tải trước CSS lỗi)
const CHUNK_ERROR = /dynamically imported module|Importing a module script failed|Unable to preload CSS/i

export const isChunkLoadError = (error: unknown) => error instanceof Error && CHUNK_ERROR.test(error.message)

export const reloadPage = () => window.location.reload()
