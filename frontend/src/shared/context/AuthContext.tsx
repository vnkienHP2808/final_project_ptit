import { createContext, useState, type ReactNode } from 'react'
import authService from '@/shared/services/auth.service'
import storageService from '@/shared/services/storage.service'
import { STORAGE_ACCESS_TOKEN, STORAGE_REFRESH_TOKEN, STORAGE_USER } from '@/shared/constants/auth.constant'
import type { CurrentUser, LoginRequest, LoginResponse } from '@/shared/types/auth.type'

// 1. Define những dữ liệu sẽ được lưu trong context
type AuthContextType = {
  isLogin: boolean
  user: CurrentUser | null
  login: (payload: LoginRequest) => Promise<void>
  logout: () => Promise<void>
  clearSession: () => void
}

// 2. Tạo Context
const AuthContext = createContext<AuthContextType | undefined>(undefined)

// Đọc lại user đã lưu để giữ phiên khi tải lại trang; storage hỏng thì coi như chưa đăng nhập
const readStoredUser = (): CurrentUser | null => {
  try {
    const storedUser = storageService.get(STORAGE_USER)
    return storedUser ? (JSON.parse(storedUser) as CurrentUser) : null
  } catch {
    return null
  }
}

// Chỉ giữ thông tin người dùng; token lưu theo khoá riêng để interceptor lấy cho gọn
const toCurrentUser = (data: LoginResponse): CurrentUser => ({
  userId: data.userId,
  username: data.username,
  fullName: data.fullName,
  phone: data.phone,
  email: data.email,
  roles: data.roles
})

// 3. Tạo provider bọc ngoài Component
const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<CurrentUser | null>(readStoredUser)

  const saveSession = (data: LoginResponse) => {
    const currentUser = toCurrentUser(data)
    storageService.set(STORAGE_ACCESS_TOKEN, data.accessToken)
    storageService.set(STORAGE_REFRESH_TOKEN, data.refreshToken)
    storageService.set(STORAGE_USER, JSON.stringify(currentUser))
    setUser(currentUser)
  }

  const clearSession = () => {
    storageService.remove(STORAGE_ACCESS_TOKEN)
    storageService.remove(STORAGE_REFRESH_TOKEN)
    storageService.remove(STORAGE_USER)
    setUser(null)
  }

  const login = async (payload: LoginRequest) => {
    const response = await authService.login(payload)
    saveSession(response.data.data)
  }

  // Đăng xuất lần lượt: thu hồi refresh token phía backend rồi xoá phiên ở máy
  const logout = async () => {
    try {
      const refreshToken = storageService.get(STORAGE_REFRESH_TOKEN)
      if (refreshToken) await authService.logout({ refreshToken })
    } finally {
      clearSession()
    }
  }

  // 4. Những chỗ nào cần sử dụng giá trị của context => Bọc AuthProvider bên ngoài (app/index.tsx)
  return (
    <AuthContext.Provider value={{ isLogin: user !== null, user, login, logout, clearSession }}>
      {children}
    </AuthContext.Provider>
  )
}

export { AuthContext, AuthProvider, type AuthContextType }
