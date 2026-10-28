import axios, {
  type AxiosInstance,
  type AxiosRequestConfig,
  type AxiosResponse,
  type InternalAxiosRequestConfig
} from 'axios'
import storageService from '@/shared/services/storage.service'
import { STORAGE_ACCESS_TOKEN, STORAGE_REFRESH_TOKEN, STORAGE_USER } from '@/shared/constants/auth.constant'
import { HTTP_STATUS, type ApiResponse } from '@/shared/types/http.type'
import type { RefreshRequest, RefreshResponse } from '@/shared/types/auth.type'

// Endpoint công khai của /auth: không cần token, gặp 401 (sai mật khẩu...) phải trả thẳng về caller chứ không tự refresh
const AUTH_PUBLIC_PATHS = ['/auth/login', '/auth/refresh']

const isPublicAuthRequest = (url?: string) => !!url && AUTH_PUBLIC_PATHS.some((path) => url.startsWith(path))

class _Http {
  private readonly instance: AxiosInstance
  private readonly publicInstance: AxiosInstance
  private refreshTokenPromise: Promise<void> | null = null

  constructor() {
    this.instance = axios.create({
      baseURL: import.meta.env.VITE_BACKEND_URL, // ví dụ http://localhost:8080/api
      timeout: 10000,
      headers: {
        'Content-Type': 'application/json'
      }
    })

    // Endpoint công khai (webhook, xác thực bằng chữ ký riêng) không được gắn token
    // và không đi qua interceptor refresh: 401 ở đây là sai chữ ký, không phải hết phiên.
    this.publicInstance = axios.create({
      baseURL: import.meta.env.VITE_BACKEND_URL,
      timeout: 10000,
      headers: {
        'Content-Type': 'application/json'
      }
    })

    // Gắn access token vào mọi request, trừ /auth/login và /auth/refresh
    this.instance.interceptors.request.use(
      (config: InternalAxiosRequestConfig) => {
        const accessToken = storageService.get(STORAGE_ACCESS_TOKEN)
        if (accessToken && !isPublicAuthRequest(config.url)) {
          config.headers.Authorization = `Bearer ${accessToken}`
        }
        // Axios mặc định đang là application/json nên sẽ tự serialize FormData thành JSON
        // trước khi adapter kịp bỏ Content-Type. Xóa sớm để trình duyệt tự thêm boundary.
        if (config.data instanceof FormData) {
          config.headers.delete('Content-Type')
        }
        return config
      },
      (error) => Promise.reject(error)
    )

    // Gặp 401: thử refresh token đúng một lần rồi gửi lại request; vẫn lỗi thì xoá token và về trang đăng nhập
    this.instance.interceptors.response.use(
      (response: AxiosResponse) => response,
      async (error) => {
        const config = error.config as (AxiosRequestConfig & { isRetryWithNewToken?: boolean }) | undefined
        const isUnauthorized = error.response?.status === HTTP_STATUS.UNAUTHORIZED
        if (!config || !isUnauthorized || isPublicAuthRequest(config.url) || config.isRetryWithNewToken) {
          return Promise.reject(error)
        }
        try {
          await this.refreshAccessToken()
        } catch {
          this.clearAuthAndReturnToLogin()
          return Promise.reject(error)
        }
        config.isRetryWithNewToken = true
        return this.instance.request(config)
      }
    )
  }

  // Các request 401 cùng lúc phải đợi chung một promise, tránh gọi refresh song song nhiều lần
  private async refreshAccessToken(): Promise<void> {
    if (!this.refreshTokenPromise) {
      this.refreshTokenPromise = (async () => {
        try {
          const refreshToken = storageService.get(STORAGE_REFRESH_TOKEN) ?? ''
          const response = await this.instance.post<ApiResponse<RefreshResponse>>('/auth/refresh', {
            refreshToken
          } satisfies RefreshRequest)
          storageService.set(STORAGE_ACCESS_TOKEN, response.data.data.accessToken)
          storageService.set(STORAGE_REFRESH_TOKEN, response.data.data.refreshToken)
        } finally {
          this.refreshTokenPromise = null
        }
      })()
    }
    await this.refreshTokenPromise
  }

  private clearAuthAndReturnToLogin() {
    storageService.remove(STORAGE_ACCESS_TOKEN)
    storageService.remove(STORAGE_REFRESH_TOKEN)
    storageService.remove(STORAGE_USER)
    // Đánh dấu để trang đăng nhập báo cho người dùng biết vì sao bị đưa về đây
    window.location.replace('/login?expired=1')
  }

  /**
   * @param T: kiểu dữ liệu trong `data` của ApiResponse<T> trả về từ backend
   * @param url: đường dẫn API (baseURL đã chứa VITE_BACKEND_URL)
   * @param config: cấu hình phụ của axios khi cần tùy chỉnh
   * @returns
   * Ví dụ sử dụng
   * const response = await http.get<ApiResponse<SpringPage<Product>>>('/products')
   * Kiểu ApiResponse, ErrorResponse, SpringPage nằm trong shared/types/http.type.ts
   * Kiểu nghiệp vụ của từng miền nằm trong shared/types/*.type.ts
   */
  get<T>(url: string, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.get(url, config)
  }

  post<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.post(url, data, config)
  }

  put<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.put(url, data, config)
  }

  delete<T>(url: string, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.delete(url, config)
  }

  patch<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.patch(url, data, config)
  }

  /**
   * Gọi endpoint công khai không kèm Bearer token và không tự refresh khi 401.
   * Dùng cho webhook có cơ chế xác thực riêng (HMAC) hoặc endpoint public thật sự.
   */
  postPublic<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.publicInstance.post(url, data, config)
  }
}

const http = new _Http()

export default http
