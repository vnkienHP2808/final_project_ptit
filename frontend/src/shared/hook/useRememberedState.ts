import { useEffect, useState, type Dispatch, type SetStateAction } from 'react'

// Bộ nhớ trong phiên làm việc (mất khi tải lại trang): giữ bộ lọc, trang, số dòng của danh sách
// khi người dùng mở trang chi tiết rồi quay lại bằng breadcrumb hoặc nút Back.
const memory = new Map<string, unknown>()

/** Như useState nhưng nhớ giá trị cuối cùng theo khóa sau khi component bị gỡ */
const useRememberedState = <T>(key: string, initial: T): [T, Dispatch<SetStateAction<T>>] => {
  const [value, setValue] = useState<T>(() => (memory.has(key) ? (memory.get(key) as T) : initial))
  useEffect(() => {
    memory.set(key, value)
  }, [key, value])
  return [value, setValue]
}

/** Chỉ dùng trong test và khi đăng xuất: quên mọi giá trị đã nhớ */
export const __resetRememberedState = () => memory.clear()

export default useRememberedState
