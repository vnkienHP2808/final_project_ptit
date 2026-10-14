# 05. Quản lý state và custom hook

## Chọn mức state

Luôn chọn mức **thấp nhất** đủ dùng. Đừng đưa mọi thứ lên toàn cục.

| Phạm vi | Dùng | Ví dụ |
|---|---|---|
| Trong một component | `useState` | mở/đóng modal, giá trị ô tìm kiếm |
| Chia sẻ cha–con vài cấp | truyền props | danh sách đã lọc |
| Toàn ứng dụng | Context + custom hook | người đăng nhập, loading toàn cục, theme |
| Dữ liệu từ server | gọi trong `useEffect` qua service | danh sách sản phẩm |

Dự án **chưa dùng** thư viện state ngoài (Redux, Zustand) và **chưa dùng** React Query. Muốn thêm thì phải bàn với cả nhóm trước.

## Mẫu tạo Context

Theo đúng 6 bước đã chốt trong `src/shared/context/guiline.txt`:

1. Định nghĩa dữ liệu sẽ lưu trong context (viết `interface`).
2. Tạo Context bằng `createContext`.
3. Tạo Provider bọc ngoài.
4. Bọc Provider ở nơi cần (thường là `app/index.tsx`).
5. Tạo custom hook để lấy giá trị, kèm kiểm tra dùng ngoài Provider.
6. Component dùng hook đó, **không** gọi `useContext` trực tiếp.

```tsx
// shared/context/AuthContext.tsx
interface AuthContextValue {
  user: CurrentUser | null
  login: (payload: LoginRequest) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  // ...
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export { AuthContext }
```

```ts
// shared/hook/useAuthenHook.ts
const useAuthenHook = () => {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuthenHook phải nằm trong AuthProvider')
  return ctx
}
export default useAuthenHook
```

Ném lỗi ở bước 5 là cố ý: dùng hook ngoài Provider là lỗi lập trình, phải phát hiện ngay lúc dev chứ không để `undefined` lan xuống.

> `useAuthenHook.ts` hiện đang hardcode `isLogin = true`. Đây là chỗ giữ chỗ của base template, phải thay bằng Context thật khi làm màn hình đăng nhập.

## Quy ước custom hook

- Tên bắt đầu bằng `use`, đặt trong `shared/hook/`.
- Một hook làm một việc. Hook vừa gọi API vừa quản lý modal vừa format dữ liệu là dấu hiệu phải tách.
- Hook trả về object có tên rõ ràng (`{ data, isLoading, refetch }`), không trả mảng vị trí trừ khi chỉ có hai giá trị.
- Hook không được chứa JSX.

## Tránh các lỗi thường gặp

- **Không đặt dữ liệu server vào Context toàn cục** chỉ vì ngại truyền props. Context đổi giá trị sẽ render lại toàn bộ cây bên dưới.
- **Không đồng bộ hai nguồn sự thật.** Dữ liệu đã có trong server state thì đừng copy thêm vào `useState` rồi tự giữ cho khớp.
- **Dọn dẹp side effect.** `useEffect` có timer, listener, hay request phải huỷ khi unmount (`AbortController`).
- **Không gọi API trong vòng lặp render.** Gọi trong `useEffect` với dependency đúng.
