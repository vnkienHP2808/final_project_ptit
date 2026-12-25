// Khớp với WarehouseResponse của backend (GET /api/warehouses)
interface Warehouse {
  id: number
  name: string
  address: string | null
  isDefault: boolean
}

export type { Warehouse }
