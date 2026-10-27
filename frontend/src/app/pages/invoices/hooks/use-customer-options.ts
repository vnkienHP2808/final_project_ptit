import { useEffect, useRef, useState } from 'react'
import customerService from '@/shared/services/customer.service'
import type { Customer } from '@/shared/types/customer.type'

// Nạp danh sách khách hàng cho bộ lọc hóa đơn; tìm phía server sau khi người dùng ngừng gõ
const useCustomerOptions = () => {
  const [customers, setCustomers] = useState<Customer[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const searchTimer = useRef<number | null>(null)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)

    const fetchInitial = async () => {
      try {
        const response = await customerService.getList(0, 20)
        if (!isCancelled) setCustomers(response.data.data.content)
      } catch {
        // Bộ lọc khách hàng không chặn trang; lỗi tải danh sách sẽ chỉ để trống select
        if (!isCancelled) setCustomers([])
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchInitial()

    return () => {
      isCancelled = true
      if (searchTimer.current) window.clearTimeout(searchTimer.current)
    }
  }, [])

  const searchCustomers = (keyword: string) => {
    if (searchTimer.current) window.clearTimeout(searchTimer.current)
    setIsLoading(true)

    // Đợi người dùng ngừng gõ 350ms để tránh gọi API liên tục
    searchTimer.current = window.setTimeout(async () => {
      try {
        const response = await customerService.getList(0, 20, keyword.trim() || undefined)
        setCustomers(response.data.data.content)
      } catch {
        setCustomers([])
      } finally {
        setIsLoading(false)
      }
    }, 350)
  }

  return { customers, isLoading, searchCustomers }
}

export default useCustomerOptions
