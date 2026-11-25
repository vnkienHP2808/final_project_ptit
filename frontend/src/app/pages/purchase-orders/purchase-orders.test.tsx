// Test trang Phiếu nhập: mock service và quyền, bọc ToastProvider + ConfirmProvider giống Root.tsx
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import type { PurchaseOrderDetail, PurchaseOrderListItem } from '@/shared/types/purchase-order.type'
import PurchaseOrdersPage from './index'

const svc = vi.hoisted(() => ({
  getList: vi.fn(),
  getDetail: vi.fn(),
  importProduct: vi.fn(),
  update: vi.fn(),
  complete: vi.fn(),
  cancel: vi.fn(),
  supplierList: vi.fn()
}))
const auth = vi.hoisted(() => ({ roles: ['WAREHOUSE_STAFF'] as RoleCode[] }))

vi.mock('@/shared/services/purchase-order.service', () => ({
  default: {
    getList: svc.getList,
    getDetail: svc.getDetail,
    importProduct: svc.importProduct,
    update: svc.update,
    complete: svc.complete,
    cancel: svc.cancel
  }
}))
vi.mock('@/shared/services/supplier.service', () => ({ default: { getList: svc.supplierList } }))
vi.mock('@/shared/services/product.service', () => ({ default: { getList: vi.fn(), getDetail: vi.fn() } }))
vi.mock('@/shared/services/tax-category.service', () => ({ default: { getList: vi.fn() } }))
vi.mock('@/shared/hook/useWarehouseOptions', () => ({
  default: () => ({ warehouses: [], defaultWarehouse: undefined, isLoading: false, loadError: null, reload: vi.fn() })
}))
vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ user: { roles: auth.roles } }) }))

const page = <T,>(content: T[], totalElements = content.length) => ({
  data: { data: { content, totalElements, totalPages: Math.max(1, Math.ceil(totalElements / 10)) } }
})

const ORDERS: PurchaseOrderListItem[] = [
  {
    id: 1,
    code: 'PN-000001',
    nameSupplier: 'Công ty May Việt',
    nameWarehouse: 'Kho chính',
    supplierInvoiceNo: 'HD-77',
    date: '2026-10-20',
    dueDate: null,
    paidAmount: 0,
    totalAmount: 1_250_000,
    paymentStatus: 'UNPAID',
    status: 'DRAFT'
  },
  {
    id: 2,
    code: 'PN-000002',
    nameSupplier: 'Công ty Giày Nam',
    nameWarehouse: 'Kho chính',
    supplierInvoiceNo: null,
    date: '2026-10-21',
    dueDate: '2026-11-20',
    paidAmount: 500_000,
    totalAmount: 800_000,
    paymentStatus: 'PARTIAL',
    status: 'COMPLETED'
  }
]

const DETAIL: PurchaseOrderDetail = {
  id: 2,
  code: 'PN-000002',
  supplierName: 'Công ty Giày Nam',
  warehouseName: 'Kho chính',
  supplierInvoiceNo: null,
  date: '2026-10-21',
  dueDate: '2026-11-20',
  status: 'COMPLETED',
  subtotal: 727_273,
  taxAmount: 72_727,
  totalAmount: 800_000,
  note: null,
  items: [
    {
      variantId: 5,
      sku: 'GIAY-40',
      quantity: 2,
      unit: 'đôi',
      unitCost: 363_636.5,
      taxRate: 10,
      taxAmount: 72_727,
      lineTotal: 800_000
    }
  ]
}

const renderPage = () =>
  render(
    <ToastProvider>
      <ConfirmProvider>
        <PurchaseOrdersPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const rowOf = (code: string) => screen.getByText(code).closest('tr') as HTMLElement

beforeEach(() => {
  vi.clearAllMocks()
  auth.roles = ['WAREHOUSE_STAFF']
  svc.getList.mockResolvedValue(page(ORDERS))
  svc.supplierList.mockResolvedValue(page([]))
  svc.getDetail.mockResolvedValue({ data: { data: DETAIL } })
  svc.cancel.mockResolvedValue({ data: { message: 'Đã hủy phiếu nhập', data: { code: 'PN-000001' } } })
  svc.complete.mockResolvedValue({ data: { message: 'Đã chốt phiếu nhập', data: { code: 'PN-000001' } } })
})

describe('Trang Phiếu nhập', () => {
  it('shows the orders with money, dates and the old status labels', async () => {
    renderPage()
    expect(await screen.findByText('PN-000001')).toBeInTheDocument()
    expect(svc.getList).toHaveBeenCalledWith(0, 10, undefined, undefined)
    const draft = rowOf('PN-000001')
    expect(within(draft).getByText('Công ty May Việt')).toBeInTheDocument()
    expect(within(draft).getByText('20/10/2026')).toBeInTheDocument()
    expect(draft.textContent).toContain('1.250.000')
    expect(within(draft).getByText('Nháp')).toBeInTheDocument()
    expect(within(draft).getByText('Chưa trả')).toBeInTheDocument()
    const done = rowOf('PN-000002')
    expect(within(done).getByText('Hoàn tất')).toBeInTheDocument()
    expect(within(done).getByText('Trả một phần')).toBeInTheDocument()
    expect(screen.getByText('Tổng cộng 2 phiếu nhập')).toBeInTheDocument()
  })

  it('shows write actions only on draft orders for writers', async () => {
    renderPage()
    await screen.findByText('PN-000001')
    expect(screen.getByRole('button', { name: 'Lập phiếu nhập' })).toBeInTheDocument()
    const draft = rowOf('PN-000001')
    expect(within(draft).getByRole('button', { name: 'Sửa phiếu nháp' })).toBeInTheDocument()
    expect(within(draft).getByRole('button', { name: 'Chốt phiếu nhập' })).toBeInTheDocument()
    expect(within(draft).getByRole('button', { name: 'Hủy phiếu nháp' })).toBeInTheDocument()
    const done = rowOf('PN-000002')
    expect(within(done).getByRole('button', { name: 'Xem chi tiết' })).toBeInTheDocument()
    expect(within(done).queryByRole('button', { name: 'Hủy phiếu nháp' })).not.toBeInTheDocument()
  })

  it('hides every write button from a read-only accountant', async () => {
    auth.roles = ['ACCOUNTANT']
    renderPage()
    await screen.findByText('PN-000001')
    expect(screen.queryByRole('button', { name: 'Lập phiếu nhập' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Sửa phiếu nháp' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Chốt phiếu nhập' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Hủy phiếu nháp' })).not.toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: 'Xem chi tiết' })).toHaveLength(2)
  })

  it('cancels a draft only after the danger confirm, and "Giữ lại" does nothing', async () => {
    renderPage()
    await screen.findByText('PN-000001')

    await userEvent.click(within(rowOf('PN-000001')).getByRole('button', { name: 'Hủy phiếu nháp' }))
    const confirmBox = await screen.findByRole('dialog', { name: 'Hủy phiếu nhập PN-000001?' })
    expect(
      within(confirmBox).getByText('Phiếu nháp sẽ chuyển sang Đã hủy. Hành động này không thể hoàn tác.')
    ).toBeInTheDocument()
    expect(within(confirmBox).getByRole('button', { name: 'Hủy phiếu' })).toHaveClass('sb-btn--danger')
    await userEvent.click(within(confirmBox).getByRole('button', { name: 'Giữ lại' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(svc.cancel).not.toHaveBeenCalled()

    await userEvent.click(within(rowOf('PN-000001')).getByRole('button', { name: 'Hủy phiếu nháp' }))
    await userEvent.click(
      within(await screen.findByRole('dialog', { name: 'Hủy phiếu nhập PN-000001?' })).getByRole('button', {
        name: 'Hủy phiếu'
      })
    )
    await waitFor(() => expect(svc.cancel).toHaveBeenCalledWith(1))
    expect(await screen.findByText('Đã hủy phiếu nhập · PN-000001')).toBeInTheDocument()
    await waitFor(() => expect(svc.getList).toHaveBeenCalledTimes(2))
  })

  it('completes a draft after the confirm with the old texts', async () => {
    renderPage()
    await screen.findByText('PN-000001')
    await userEvent.click(within(rowOf('PN-000001')).getByRole('button', { name: 'Chốt phiếu nhập' }))
    const confirmBox = await screen.findByRole('dialog', { name: 'Chốt phiếu nhập PN-000001?' })
    expect(
      within(confirmBox).getByText(
        'Phiếu sẽ chuyển sang Hoàn tất, tăng tồn kho, cập nhật giá vốn trung bình và ghi công nợ nhà cung cấp.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(confirmBox).getByRole('button', { name: 'Chốt phiếu' }))
    await waitFor(() => expect(svc.complete).toHaveBeenCalledWith(1))
  })

  it('pages through the list and resets to the first page when the page size changes', async () => {
    svc.getList.mockResolvedValue(page(ORDERS, 25))
    renderPage()
    await screen.findByText('PN-000001')
    await userEvent.click(screen.getByRole('button', { name: '2' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(1, 10, undefined, undefined))

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Số dòng mỗi trang' }), '20 / trang')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 20, undefined, undefined))
  })

  it('filters by import date and clears the filter', async () => {
    renderPage()
    await screen.findByText('PN-000001')
    const dateInput = screen.getByRole('textbox', { name: 'Lọc theo ngày nhập' })
    await userEvent.type(dateInput, '21/10/2026')
    await userEvent.tab()
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 10, undefined, '2026-10-21'))

    await userEvent.click(screen.getByRole('button', { name: 'Xóa lọc' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 10, undefined, undefined))
    expect(dateInput).toHaveValue('')
  })

  it('shows the load error with a retry button', async () => {
    svc.getList.mockRejectedValueOnce(new Error('boom'))
    renderPage()
    expect(await screen.findByText('Không tải được danh sách phiếu nhập')).toBeInTheDocument()
    svc.getList.mockResolvedValue(page(ORDERS))
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('PN-000001')).toBeInTheDocument()
  })

  it('opens the detail as an xl dialog with the lines and a total row', async () => {
    renderPage()
    await screen.findByText('PN-000002')
    await userEvent.click(within(rowOf('PN-000002')).getByRole('button', { name: 'Xem chi tiết' }))
    const detail = await screen.findByRole('dialog', { name: 'Chi tiết phiếu nhập' })
    expect(detail).toHaveClass('sb-dialog--xl')
    expect(await within(detail).findByText('GIAY-40')).toBeInTheDocument()
    expect(svc.getDetail).toHaveBeenCalledWith(2)
    expect(within(detail).getByText('1 dòng hàng · 2 sản phẩm')).toBeInTheDocument()
    const summary = within(detail).getByText('Tổng kết phiếu nhập').closest('tfoot') as HTMLElement
    expect(summary.textContent).toContain('727.273')
    expect(summary.textContent).toContain('72.727')
    expect(summary.textContent).toContain('800.000')
    expect(within(detail).getByText('20/11/2026')).toBeInTheDocument()
    expect(detail.textContent).not.toContain('NaN')
  })
})
