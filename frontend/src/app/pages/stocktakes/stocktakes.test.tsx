// Test trang Kiểm kê: mock service, bọc ToastProvider + ConfirmProvider giống Root.tsx
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs from 'dayjs'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import { STOCKTAKE_ROLES } from '@/shared/constants/menu.constant'
import type { StocktakeDetail, StocktakeItem, StocktakeSummary } from '@/shared/types/stocktake.type'
import type { Warehouse } from '@/shared/types/warehouse.type'
import StocktakesPage from './index'

const svc = vi.hoisted(() => ({
  getList: vi.fn(),
  getDetail: vi.fn(),
  remove: vi.fn(),
  create: vi.fn(),
  updateItems: vi.fn(),
  submit: vi.fn(),
  approve: vi.fn(),
  reject: vi.fn(),
  getWarehouses: vi.fn(),
  getCategories: vi.fn()
}))

vi.mock('@/shared/services/stocktake.service', () => ({
  default: {
    getList: svc.getList,
    getDetail: svc.getDetail,
    remove: svc.remove,
    create: svc.create,
    updateItems: svc.updateItems,
    submit: svc.submit,
    approve: svc.approve,
    reject: svc.reject
  }
}))
vi.mock('@/shared/services/warehouse.service', () => ({ default: { getList: svc.getWarehouses } }))
vi.mock('@/shared/services/category.service', () => ({ default: { getOptions: svc.getCategories } }))

const WAREHOUSES: Warehouse[] = [
  { id: 1, name: 'Kho phụ', address: null, isDefault: false },
  { id: 2, name: 'Kho chính', address: 'Hà Nội', isDefault: true }
]

const summary = (overrides: Partial<StocktakeSummary>): StocktakeSummary => ({
  id: 1,
  code: 'KK-0001',
  warehouseName: 'Kho chính',
  stocktakeDate: '2026-10-30',
  status: 'DRAFT',
  note: null,
  rejectReason: null,
  createdByName: 'Nhân viên kho',
  approvedByName: null,
  ...overrides
})

const STOCKTAKES: StocktakeSummary[] = [
  summary({ id: 1, code: 'KK-0001', status: 'DRAFT', note: 'Kiểm kê cuối tháng' }),
  summary({ id: 2, code: 'KK-0002', status: 'PENDING_APPROVAL' }),
  summary({ id: 3, code: 'KK-0003', status: 'APPROVED', approvedByName: 'Chủ cửa hàng' }),
  summary({ id: 4, code: 'KK-0004', status: 'REJECTED', rejectReason: 'Số đếm chưa khớp' })
]

const item = (overrides: Partial<StocktakeItem>): StocktakeItem => ({
  id: 100,
  variantId: 10,
  sku: 'SKU-A',
  variantName: 'Sữa tươi 1L',
  unit: 'hộp',
  categoryId: 5,
  categoryName: 'Đồ uống',
  systemQuantity: 10,
  actualQuantity: null,
  difference: null,
  ...overrides
})

const ITEMS: StocktakeItem[] = [
  item({ id: 100, variantId: 10, sku: 'SKU-A', variantName: 'Sữa tươi 1L', systemQuantity: 10 }),
  item({
    id: 101,
    variantId: 11,
    sku: 'SKU-B',
    variantName: 'Bánh quy',
    categoryId: 6,
    categoryName: 'Bánh kẹo',
    systemQuantity: 20
  })
]

const detailOf = (s: StocktakeSummary, items: StocktakeItem[] = ITEMS): StocktakeDetail => ({
  stocktakeResponse: s,
  items
})

const ok = <T,>(data: T, message = 'OK') => Promise.resolve({ data: { code: 200, message, data } })
const apiError = (message: string) =>
  Promise.reject(
    Object.assign(new Error(message), { isAxiosError: true, response: { status: 400, data: { message } } })
  )

const renderPage = () =>
  render(
    <ToastProvider>
      <ConfirmProvider>
        <StocktakesPage />
      </ConfirmProvider>
    </ToastProvider>
  )

const rowOf = async (text: string) => (await screen.findByText(text)).closest('tr') as HTMLElement

const openDetail = async (code: string) => {
  const row = await rowOf(code)
  await userEvent.click(within(row).getByRole('button', { name: 'Xem chi tiết phiếu kiểm kê' }))
  return screen.findByRole('dialog', { name: 'Chi tiết phiếu kiểm kê' })
}

beforeEach(() => {
  vi.clearAllMocks()
  svc.getList.mockImplementation(() => ok({ content: STOCKTAKES, totalElements: 25, totalPages: 3 }))
  svc.getWarehouses.mockImplementation(() => ok(WAREHOUSES))
  svc.getCategories.mockImplementation(() =>
    ok({
      content: [
        { id: 5, name: 'Đồ uống' },
        { id: 6, name: 'Bánh kẹo' }
      ]
    })
  )
  svc.getDetail.mockImplementation((id: number) => ok(detailOf(STOCKTAKES.find((s) => s.id === id) ?? STOCKTAKES[0])))
})

describe('danh sách', () => {
  it('hiện phiếu với trạng thái và thao tác theo trạng thái', async () => {
    renderPage()
    const draft = await rowOf('KK-0001')
    expect(within(draft).getByText('Nháp')).toBeInTheDocument()
    expect(within(draft).getByRole('button', { name: 'Gửi duyệt phiếu kiểm kê' })).toBeInTheDocument()
    expect(within(draft).getByRole('button', { name: 'Xóa phiếu kiểm kê nháp' })).toBeInTheDocument()
    expect(within(draft).queryByRole('button', { name: 'Duyệt phiếu kiểm kê' })).toBeNull()

    const pending = await rowOf('KK-0002')
    expect(within(pending).getByText('Chờ duyệt')).toBeInTheDocument()
    expect(within(pending).getByRole('button', { name: 'Duyệt phiếu kiểm kê' })).toBeInTheDocument()
    expect(within(pending).getByRole('button', { name: 'Từ chối phiếu kiểm kê' })).toBeInTheDocument()
    expect(within(pending).queryByRole('button', { name: 'Gửi duyệt phiếu kiểm kê' })).toBeNull()

    const approved = await rowOf('KK-0003')
    expect(within(approved).getByText('Đã duyệt')).toBeInTheDocument()
    expect(within(approved).getAllByRole('button')).toHaveLength(1)

    const rejected = await rowOf('KK-0004')
    expect(within(rejected).getByText('Bị từ chối')).toBeInTheDocument()
    expect(within(rejected).getByText('Lý do: Số đếm chưa khớp')).toBeInTheDocument()
    expect(within(rejected).getByRole('button', { name: 'Gửi duyệt phiếu kiểm kê' })).toBeInTheDocument()
    expect(within(rejected).queryByRole('button', { name: 'Xóa phiếu kiểm kê nháp' })).toBeNull()
  })

  it('trang chỉ mở cho vai trò được duyệt phiếu ở backend (kho, chủ)', () => {
    // Backend cho OWNER và WAREHOUSE_STAFF duyệt/từ chối; route /stocktakes chặn theo đúng danh sách này
    expect(STOCKTAKE_ROLES).toEqual(['WAREHOUSE_STAFF', 'OWNER'])
  })

  it('không có ant design trong DOM', async () => {
    const { container } = renderPage()
    await rowOf('KK-0001')
    expect(container.querySelector('[class*="ant-"]')).toBeNull()
  })

  it('lọc trạng thái, kho và xóa lọc gọi lại API từ trang đầu', async () => {
    renderPage()
    await rowOf('KK-0001')
    await userEvent.selectOptions(screen.getByLabelText('Trạng thái'), 'PENDING_APPROVAL')
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 10, { status: 'PENDING_APPROVAL' }))
    await userEvent.selectOptions(screen.getByLabelText('Kho kiểm kê'), '2')
    await waitFor(() =>
      expect(svc.getList).toHaveBeenLastCalledWith(0, 10, { status: 'PENDING_APPROVAL', warehouseId: 2 })
    )
    await userEvent.click(screen.getByRole('button', { name: 'Xóa lọc' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(0, 10, {}))
  })

  it('phân trang đếm từ 1 trên giao diện, gọi API từ 0', async () => {
    renderPage()
    await rowOf('KK-0001')
    await userEvent.click(screen.getByRole('button', { name: '2' }))
    await waitFor(() => expect(svc.getList).toHaveBeenLastCalledWith(1, 10, {}))
  })

  it('danh sách trống mời tạo phiếu đầu tiên', async () => {
    svc.getList.mockImplementation(() => ok({ content: [], totalElements: 0, totalPages: 0 }))
    renderPage()
    expect(await screen.findByText('Chưa có phiếu kiểm kê nào')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Tạo phiếu kiểm kê đầu tiên' }))
    expect(await screen.findByRole('dialog', { name: 'Tạo phiếu kiểm kê' })).toBeInTheDocument()
  })

  it('lỗi tải danh sách hiện cảnh báo và Thử lại', async () => {
    svc.getList.mockImplementationOnce(() => apiError('Máy chủ bận'))
    renderPage()
    expect(await screen.findByText('Không tải được danh sách phiếu kiểm kê')).toBeInTheDocument()
    expect(screen.getByText('Máy chủ bận')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await rowOf('KK-0001')).toBeInTheDocument()
  })
})

describe('hộp xác nhận', () => {
  it('gửi duyệt: giữ câu hỏi cũ, Để sau thì không gửi', async () => {
    renderPage()
    const row = await rowOf('KK-0001')
    await userEvent.click(within(row).getByRole('button', { name: 'Gửi duyệt phiếu kiểm kê' }))
    const dialog = await screen.findByRole('dialog', { name: 'Gửi phiếu kiểm kê để duyệt?' })
    expect(
      within(dialog).getByText('Sau khi gửi, phiếu sẽ chuyển sang Chờ duyệt và không thể sửa số đếm nữa.')
    ).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Để sau' }))
    expect(svc.submit).not.toHaveBeenCalled()

    svc.submit.mockImplementation(() => ok(null, 'Đã gửi duyệt'))
    await userEvent.click(within(row).getByRole('button', { name: 'Gửi duyệt phiếu kiểm kê' }))
    const again = await screen.findByRole('dialog', { name: 'Gửi phiếu kiểm kê để duyệt?' })
    await userEvent.click(within(again).getByRole('button', { name: 'Gửi duyệt' }))
    await waitFor(() => expect(svc.submit).toHaveBeenCalledWith(1))
    expect(await screen.findByText('Đã gửi duyệt')).toBeInTheDocument()
  })

  it('xóa phiếu nháp: hộp nguy hiểm, nút Xóa phiếu / Giữ lại', async () => {
    svc.remove.mockImplementation(() => ok(null, 'Đã xóa phiếu'))
    renderPage()
    const row = await rowOf('KK-0001')
    const reloadsBefore = svc.getList.mock.calls.length
    await userEvent.click(within(row).getByRole('button', { name: 'Xóa phiếu kiểm kê nháp' }))
    const dialog = await screen.findByRole('dialog', { name: 'Xóa phiếu kiểm kê KK-0001?' })
    expect(within(dialog).getByText('Phiếu nháp và toàn bộ số đếm đã nhập sẽ bị xóa vĩnh viễn.')).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Giữ lại' })).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Xóa phiếu' }))
    await waitFor(() => expect(svc.remove).toHaveBeenCalledWith(1))
    await waitFor(() => expect(svc.getList.mock.calls.length).toBeGreaterThan(reloadsBefore))
  })

  it('duyệt phiếu: câu hỏi cũ, lỗi backend hiện toast', async () => {
    svc.approve.mockImplementation(() => apiError('Phiếu đã được duyệt'))
    renderPage()
    const row = await rowOf('KK-0002')
    await userEvent.click(within(row).getByRole('button', { name: 'Duyệt phiếu kiểm kê' }))
    const dialog = await screen.findByRole('dialog', { name: 'Duyệt phiếu kiểm kê?' })
    expect(
      within(dialog).getByText(
        'Tồn kho sẽ được điều chỉnh theo chênh lệch thực tế - hệ thống của từng biến thể đã nhập.'
      )
    ).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Duyệt và điều chỉnh tồn' }))
    await waitFor(() => expect(svc.approve).toHaveBeenCalledWith(2))
    expect(await screen.findByText('Phiếu đã được duyệt')).toBeInTheDocument()
  })
})

describe('từ chối phiếu', () => {
  it('bắt nhập lý do, rồi gửi lý do đã cắt khoảng trắng', async () => {
    svc.reject.mockImplementation(() => ok(null, 'Đã từ chối phiếu'))
    renderPage()
    const row = await rowOf('KK-0002')
    await userEvent.click(within(row).getByRole('button', { name: 'Từ chối phiếu kiểm kê' }))
    const dialog = await screen.findByRole('dialog', { name: 'Từ chối phiếu KK-0002 · Chờ duyệt' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Từ chối phiếu' }))
    expect(await screen.findByText('Vui lòng nhập lý do từ chối')).toBeInTheDocument()
    expect(svc.reject).not.toHaveBeenCalled()

    await userEvent.type(within(dialog).getByLabelText('Lý do từ chối'), '  Sai số lượng  ')
    expect(within(dialog).getByText('16/500')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Từ chối phiếu' }))
    await waitFor(() => expect(svc.reject).toHaveBeenCalledWith(2, { reason: 'Sai số lượng' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: /Từ chối phiếu KK-0002/ })).toBeNull())
  })
})

describe('tạo phiếu', () => {
  it('chọn sẵn kho mặc định, gửi ngày YYYY-MM-DD rồi mở chi tiết phiếu mới', async () => {
    const created = summary({ id: 9, code: 'KK-0009' })
    svc.create.mockImplementation(() => ok(detailOf(created), 'Đã tạo phiếu'))
    svc.getDetail.mockImplementation(() => ok(detailOf(created)))
    renderPage()
    await rowOf('KK-0001')
    await userEvent.click(screen.getByRole('button', { name: 'Tạo phiếu kiểm kê' }))
    const dialog = await screen.findByRole('dialog', { name: 'Tạo phiếu kiểm kê' })
    await waitFor(() => expect(within(dialog).getByLabelText('Kho kiểm kê')).toHaveValue('2'))
    expect(within(dialog).getByLabelText('Ngày kiểm kê')).toHaveValue(dayjs().format('DD/MM/YYYY'))

    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo phiếu' }))
    await waitFor(() =>
      expect(svc.create).toHaveBeenCalledWith({
        warehouseId: 2,
        stocktakeDate: dayjs().format('YYYY-MM-DD'),
        note: undefined
      })
    )
    await waitFor(() => expect(svc.getDetail).toHaveBeenCalledWith(9))
    expect(await screen.findByRole('dialog', { name: 'Chi tiết phiếu kiểm kê' })).toBeInTheDocument()
  })

  it('gửi ghi chú đã cắt khoảng trắng và kho người dùng chọn', async () => {
    svc.create.mockImplementation(() => apiError('Kho đang có phiếu chưa duyệt'))
    renderPage()
    await rowOf('KK-0001')
    await userEvent.click(screen.getByRole('button', { name: 'Tạo phiếu kiểm kê' }))
    const dialog = await screen.findByRole('dialog', { name: 'Tạo phiếu kiểm kê' })
    await waitFor(() => expect(within(dialog).getByLabelText('Kho kiểm kê')).toHaveValue('2'))
    await userEvent.selectOptions(within(dialog).getByLabelText('Kho kiểm kê'), '1')
    await userEvent.type(within(dialog).getByLabelText('Ghi chú'), ' Định kỳ ')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo phiếu' }))
    await waitFor(() =>
      expect(svc.create).toHaveBeenCalledWith(expect.objectContaining({ warehouseId: 1, note: 'Định kỳ' }))
    )
    expect(await screen.findByText('Kho đang có phiếu chưa duyệt')).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Tạo phiếu kiểm kê' })).toBeInTheDocument()
  })

  it('ngày sai hoặc ở tương lai thì không tạo phiếu', async () => {
    renderPage()
    await rowOf('KK-0001')
    await userEvent.click(screen.getByRole('button', { name: 'Tạo phiếu kiểm kê' }))
    const dialog = await screen.findByRole('dialog', { name: 'Tạo phiếu kiểm kê' })
    const date = within(dialog).getByLabelText('Ngày kiểm kê')
    await userEvent.clear(date)
    await userEvent.type(date, dayjs().add(2, 'day').format('DD/MM/YYYY'))
    await userEvent.tab()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Tạo phiếu' }))
    expect(await screen.findByText('Vui lòng chọn ngày kiểm kê hợp lệ')).toBeInTheDocument()
    expect(svc.create).not.toHaveBeenCalled()
  })
})

describe('chi tiết phiếu', () => {
  it('chênh lệch = thực tế − hệ thống, dương xanh, âm đỏ', async () => {
    renderPage()
    const dialog = await openDetail('KK-0001')
    const milk = within(dialog).getByRole('textbox', { name: 'Số đếm thực tế Sữa tươi 1L' })
    const biscuit = within(dialog).getByRole('textbox', { name: 'Số đếm thực tế Bánh quy' })

    await userEvent.type(milk, '12')
    await userEvent.type(biscuit, '17,5')
    await userEvent.tab()

    const milkRow = within(dialog).getByText('SKU-A').closest('tr') as HTMLElement
    const biscuitRow = within(dialog).getByText('SKU-B').closest('tr') as HTMLElement
    const plus = within(milkRow).getByText('+2')
    expect(plus.className).toContain('--money-positive')
    const minus = within(biscuitRow).getByText('-2,5')
    expect(minus.className).toContain('--money-negative')
    expect(within(dialog).getByText('2/2 đã nhập')).toBeInTheDocument()
  })

  it('lưu số đếm gửi đủ dòng, sau đó mới gửi duyệt được', async () => {
    const draft = STOCKTAKES[0]
    svc.updateItems.mockImplementation(() =>
      ok(
        detailOf(draft, [
          { ...ITEMS[0], actualQuantity: 8, difference: -2 },
          { ...ITEMS[1], actualQuantity: null }
        ]),
        'Đã lưu số đếm'
      )
    )
    renderPage()
    const dialog = await openDetail('KK-0001')
    const save = within(dialog).getByRole('button', { name: 'Lưu số đếm' })
    const submit = within(dialog).getByRole('button', { name: 'Gửi duyệt' })
    expect(save).toBeDisabled()
    expect(submit).toBeDisabled()

    await userEvent.type(within(dialog).getByRole('textbox', { name: 'Số đếm thực tế Sữa tươi 1L' }), '8')
    expect(within(dialog).getByText('Có số đếm chưa được lưu')).toBeInTheDocument()
    expect(submit).toBeDisabled()
    await userEvent.click(save)
    await waitFor(() =>
      expect(svc.updateItems).toHaveBeenCalledWith(1, [
        { variantId: 10, actualQuantity: 8 },
        { variantId: 11, actualQuantity: null }
      ])
    )
    expect(await screen.findByText('Đã lưu số đếm')).toBeInTheDocument()
    await waitFor(() => expect(within(dialog).getByRole('button', { name: 'Gửi duyệt' })).toBeEnabled())

    svc.submit.mockImplementation(() => ok(null, 'Đã gửi duyệt'))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Gửi duyệt' }))
    const confirm = await screen.findByRole('dialog', { name: 'Gửi phiếu kiểm kê để duyệt?' })
    await userEvent.click(within(confirm).getByRole('button', { name: 'Gửi duyệt' }))
    await waitFor(() => expect(svc.submit).toHaveBeenCalledWith(1))
  })

  it('số đếm gõ sai chặn lưu và gửi duyệt, sửa lại thì mở khóa', async () => {
    const draft = STOCKTAKES[0]
    svc.getDetail.mockImplementation(() =>
      ok(detailOf(draft, [{ ...ITEMS[0], actualQuantity: 9, difference: -1 }, ITEMS[1]]))
    )
    svc.updateItems.mockImplementation(() => ok(detailOf(draft), 'Đã lưu số đếm'))
    renderPage()
    const dialog = await openDetail('KK-0001')
    const milk = within(dialog).getByRole('textbox', { name: 'Số đếm thực tế Sữa tươi 1L' })
    await waitFor(() => expect(within(dialog).getByRole('button', { name: 'Gửi duyệt' })).toBeEnabled())

    await userEvent.clear(milk)
    await userEvent.type(milk, 'abc')
    await userEvent.tab()
    expect(milk).toHaveAttribute('aria-invalid', 'true')
    expect(within(dialog).getByText(/Số đếm Sữa tươi 1L: Giá trị không hợp lệ/)).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Lưu số đếm' })).toBeDisabled()
    expect(within(dialog).getByRole('button', { name: 'Gửi duyệt' })).toBeDisabled()
    expect(svc.updateItems).not.toHaveBeenCalled()

    // Số âm cũng là số đếm sai
    await userEvent.clear(milk)
    await userEvent.type(milk, '-3')
    await userEvent.tab()
    expect(within(dialog).getByText(/Số đếm Sữa tươi 1L: Giá trị tối thiểu là 0/)).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Lưu số đếm' })).toBeDisabled()

    await userEvent.clear(milk)
    await userEvent.type(milk, '7')
    await userEvent.tab()
    expect(within(dialog).queryByText(/Số đếm Sữa tươi 1L:/)).toBeNull()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Lưu số đếm' }))
    await waitFor(() =>
      expect(svc.updateItems).toHaveBeenCalledWith(1, [
        { variantId: 10, actualQuantity: 7 },
        { variantId: 11, actualQuantity: null }
      ])
    )
  })

  it('lọc nhóm sản phẩm chỉ hiện biến thể thuộc nhóm', async () => {
    renderPage()
    const dialog = await openDetail('KK-0001')
    await waitFor(() =>
      expect(
        within(within(dialog).getByLabelText('Nhóm sản phẩm')).getByRole('option', { name: 'Bánh kẹo' })
      ).toBeInTheDocument()
    )
    await userEvent.selectOptions(within(dialog).getByLabelText('Nhóm sản phẩm'), '6')
    expect(within(dialog).queryByText('SKU-A')).toBeNull()
    expect(within(dialog).getByText('SKU-B')).toBeInTheDocument()
  })

  it('phiếu chờ duyệt: chỉ đọc, có Từ chối và Duyệt', async () => {
    renderPage()
    const dialog = await openDetail('KK-0002')
    expect(within(dialog).getByText('Chờ duyệt')).toBeInTheDocument()
    expect(within(dialog).getByRole('textbox', { name: 'Số đếm thực tế Sữa tươi 1L' })).toBeDisabled()
    expect(within(dialog).queryByRole('button', { name: 'Lưu số đếm' })).toBeNull()
    expect(within(dialog).queryByRole('button', { name: 'Xóa phiếu nháp' })).toBeNull()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Từ chối' }))
    expect(await screen.findByRole('dialog', { name: 'Từ chối phiếu KK-0002 · Chờ duyệt' })).toBeInTheDocument()
  })

  it('phiếu đã duyệt không còn nút ghi', async () => {
    renderPage()
    const dialog = await openDetail('KK-0003')
    expect(within(dialog).queryByRole('button', { name: 'Duyệt và điều chỉnh tồn' })).toBeNull()
    expect(within(dialog).queryByRole('button', { name: 'Từ chối' })).toBeNull()
    expect(within(dialog).queryByRole('button', { name: 'Gửi duyệt' })).toBeNull()
    expect(within(dialog).queryByRole('button', { name: 'Lưu số đếm' })).toBeNull()
  })

  it('phiếu bị từ chối hiện lý do và vẫn nhập lại được', async () => {
    renderPage()
    const dialog = await openDetail('KK-0004')
    expect(within(dialog).getByText('Phiếu đã bị từ chối')).toBeInTheDocument()
    expect(within(dialog).getByText('Số đếm chưa khớp')).toBeInTheDocument()
    expect(within(dialog).getByRole('textbox', { name: 'Số đếm thực tế Sữa tươi 1L' })).toBeEnabled()
  })

  it('lỗi tải chi tiết có Thử lại', async () => {
    svc.getDetail.mockImplementationOnce(() => apiError('Không tìm thấy phiếu'))
    renderPage()
    const dialog = await openDetail('KK-0001')
    expect(await within(dialog).findByText('Không tải được chi tiết phiếu kiểm kê')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Thử lại' }))
    expect(await within(dialog).findByText('SKU-A')).toBeInTheDocument()
  })
})
