import { useEffect, useMemo, useState } from 'react'
import { Select, Spin } from 'antd'
import supplierService from '@/shared/services/supplier.service'
import type { Supplier } from '@/shared/types/supplier.type'

interface SupplierSelectProps {
  value?: number
  onChange?: (value?: number) => void
  placeholder?: string
  allowClear?: boolean
  disabled?: boolean
  className?: string
  status?: 'error' | 'warning'
}

// Ô chọn nhà cung cấp dùng chung cho bộ lọc và form lập phiếu nhập.
// Tìm kiếm phía server, chỉ lấy nhà cung cấp đang hợp tác (ACTIVE).
const SupplierSelect = ({
  value,
  onChange,
  placeholder = 'Chọn nhà cung cấp',
  allowClear = false,
  disabled,
  className,
  status
}: SupplierSelectProps) => {
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [search, setSearch] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [selected, setSelected] = useState<Supplier | null>(null)

  useEffect(() => {
    let isCancelled = false
    setIsLoading(true)

    const timer = window.setTimeout(
      async () => {
        try {
          const response = await supplierService.getList(0, 50, search.trim() || undefined, 'ACTIVE')
          if (!isCancelled) setSuppliers(response.data.data.content)
        } catch {
          if (!isCancelled) setSuppliers([])
        } finally {
          if (!isCancelled) setIsLoading(false)
        }
      },
      search ? 350 : 0
    )

    return () => {
      isCancelled = true
      window.clearTimeout(timer)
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

  const options = useMemo(() => {
    const list = suppliers.map((supplier) => ({
      value: supplier.id,
      label: `${supplier.name} · ${supplier.code}`
    }))
    if (selected && !list.some((option) => option.value === selected.id)) {
      list.unshift({ value: selected.id, label: `${selected.name} · ${selected.code}` })
    }
    return list
  }, [suppliers, selected])

  return (
    <Select<number | undefined>
      value={value}
      onChange={(nextValue) => {
        setSelected(suppliers.find((supplier) => supplier.id === nextValue) ?? null)
        onChange?.(nextValue)
      }}
      showSearch
      filterOption={false}
      onSearch={setSearch}
      options={options}
      loading={isLoading}
      placeholder={placeholder}
      allowClear={allowClear}
      disabled={disabled}
      className={className}
      status={status}
      notFoundContent={isLoading ? <Spin size='small' /> : 'Không tìm thấy nhà cung cấp'}
    />
  )
}

export default SupplierSelect
