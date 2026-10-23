// Khớp với com.smallbizmanager.backend.dto.response.ApiResponse
interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

// Khớp với ErrorResponse do GlobalExceptionHandler trả về khi lỗi
interface ErrorResponse {
  code: string
  status: number
  message: string
  timestamp: string
}

// Page<T> của Spring Data; `number` là trang hiện tại, đánh số từ 0
interface SpringPage<T> {
  content: T[]
  totalElements: number
  totalPages: number
  number: number
  size: number
  first: boolean
  last: boolean
  empty: boolean
}

export enum HTTP_STATUS {
  OK = 200,
  CREATED = 201,
  NO_CONTENT = 204,
  BAD_REQUEST = 400,
  UNAUTHORIZED = 401,
  FORBIDDEN = 403,
  NOT_FOUND = 404,
  CONFLICT = 409,
  UNPROCESSABLE_ENTITY = 422,
  INTERNAL_SERVER_ERROR = 500,
  NOT_IMPLEMENTED = 501,
  BAD_GATEWAY = 502,
  SERVICE_UNAVAILABLE = 503
}

export type { ApiResponse, ErrorResponse, SpringPage }
