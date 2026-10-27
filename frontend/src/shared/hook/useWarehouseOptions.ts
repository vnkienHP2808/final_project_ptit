import { useCallback, useEffect, useState } from 'react'
import warehouseService from '@/shared/services/warehouse.service'
import type { Warehouse } from '@/shared/types/warehouse.type'
import { getErrorMessage } from '@/shared/utils/error.util'

// Danh sách kho dùng chung cho hóa đơn và kiểm kê; ưu tiên chọn kho mặc định
const useWarehouseOptions = () => {
  const [warehouses, setWarehouses] = useState<Warehouse[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)
    setLoadError(null)

    const fetchWarehouses = async () => {
      try {
        const response = await warehouseService.getList()
        if (!isCancelled) setWarehouses(response.data.data)
      } catch (error) {
        if (!isCancelled) setLoadError(getErrorMessage(error))
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchWarehouses()
    return () => {
      isCancelled = true
    }
  }, [reloadKey])

  const reload = useCallback(() => setReloadKey((key) => key + 1), [])
  const defaultWarehouse = warehouses.find((warehouse) => warehouse.isDefault) ?? warehouses[0]

  return { warehouses, defaultWarehouse, isLoading, loadError, reload }
}

export default useWarehouseOptions
