import '@testing-library/jest-dom/vitest'
import { __resetRememberedState } from '@/shared/hook/useRememberedState'

// Bộ lọc danh sách được nhớ trong bộ nhớ module: xóa sau mỗi test để test không ảnh hưởng nhau
afterEach(() => __resetRememberedState())
