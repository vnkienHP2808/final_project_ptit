import { createContext, useContext, useEffect } from 'react'

// Nhãn breadcrumb cấp ba của trang chi tiết (tên bản ghi). Tách setter và giá trị thành hai context
// để trang đặt nhãn không bị render lại mỗi khi nhãn đổi.
const DetailCrumbSetterContext = createContext<((label: string | undefined) => void) | null>(null)
const DetailCrumbContext = createContext<string | undefined>(undefined)

/** Trang chi tiết gọi để hiện "Trang chủ › <menu> › label"; rời trang thì nhãn tự xóa */
const useDetailCrumb = (label: string | undefined) => {
  const setLabel = useContext(DetailCrumbSetterContext)
  useEffect(() => {
    setLabel?.(label)
    return () => setLabel?.(undefined)
  }, [setLabel, label])
}

const useDetailCrumbLabel = () => useContext(DetailCrumbContext)

export { DetailCrumbContext, DetailCrumbSetterContext, useDetailCrumb, useDetailCrumbLabel }
