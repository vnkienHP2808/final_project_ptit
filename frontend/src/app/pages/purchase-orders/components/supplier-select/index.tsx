import { useEffect, useState } from 'react'
import { Combobox } from '@/shared/design-system'
import supplierService from '@/shared/services/supplier.service'
import type { Supplier } from '@/shared/types/supplier.type'

interface SupplierSelectProps {
  value?: number
  onChange?: (value?: number) => void
  placeholder?: string
  disabled?: boolean
  className?: string
  status?: 'error' | 'warning'
  'aria-label'?: string
}

const supplierLabel = (supplier: Supplier) => `${supplier.name} · ${supplier.code}`

// Ô chọn nhà cung cấp dùng chung cho bộ lọc và form lập phiếu nhập.
// Tìm kiếm phía server (Combobox đã chờ người dùng ngừng gõ), chỉ lấy nhà cung cấp đang hợp tác (ACTIVE).
// Xóa trắng ô = bỏ chọn.
const SupplierSelect = ({
  value,
  onChange,
  placeholder = 'Chọn nhà cung cấp',
  disabled,
  className,
  status,
  'aria-label': ariaLabel = 'Nhà cung cấp'
}: SupplierSelectProps) => {
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [search, setSearch] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [selected, setSelected] = useState<Supplier | null>(null)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)

    const fetchSuppliers = async () => {
      try {
        const response = await supplierService.getList(0, 50, search.trim() || undefined, 'ACTIVE')
        if (!isCancelled) setSuppliers(response.data.data.content)
      } catch {
        if (!isCancelled) setSuppliers([])
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchSuppliers()
    return () => {
      isCancelled = true
    }
  }, [search])

  // Giữ nhãn của nhà cung cấp đã chọn kể cả khi danh sách tìm kiếm thay đổi
  useEffect(() => {
    if (!value) {
      setSelected(null)
      return
    }
    if (selected?.id === value) return
    setSelected(suppliers.find((supplier) => supplier.id === value) ?? null)
  }, [value, selected, suppliers])

  return (
    <div className={className}>
      <Combobox<Supplier>
        aria-label={ariaLabel}
        value={value && selected?.id === value ? selected : null}
        onChange={(supplier) => {
          setSelected(supplier)
          onChange?.(supplier?.id)
        }}
        options={suppliers}
        getLabel={supplierLabel}
        getKey={(supplier) => supplier.id}
        onSearch={setSearch}
        loading={isLoading}
        placeholder={placeholder}
        emptyText='Không tìm thấy nhà cung cấp'
        disabled={disabled}
        error={status === 'error'}
      />
    </div>
  )
}

export default SupplierSelect
