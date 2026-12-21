import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import { AssistantPanelContext, type AssistantPanelApi } from '@/app/layout/assistant-panel/assistant-panel.context'
import type { ProductDetail } from '@/shared/types/product.type'
import ProductDetailPage from './detail'

const getDetail = vi.fn()
const removeProduct = vi.fn()
let roles: string[] = ['OWNER']

vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ user: { roles } }) }))
vi.mock('@/shared/services/product.service', () => ({
  default: {
    getDetail: (id: number) => getDetail(id),
    remove: (id: number) => removeProduct(id),
    update: vi.fn(),
    create: vi.fn()
  }
}))
vi.mock('./hooks/use-product-categories', () => ({
  default: () => ({ categories: [], isLoading: false, loadError: null, reload: vi.fn() })
}))
vi.mock('@/shared/services/tax-category.service', () => ({
  default: { getList: () => Promise.resolve({ data: { data: { content: [] } } }) }
}))

const product: ProductDetail = {
  productSumary: {
    productId: 9,
    name: 'Sữa tươi',
    description: 'Hộp giấy tiệt trùng',
    unit: 'hộp',
    categoryName: 'Đồ uống',
    taxName: 'VAT 8%',
    taxRate: 8,
    totalVariant: 2,
    totalQuantity: 40
  },
  productVariantSumaries: [
    {
      productVariantId: 11,
      sku: 'ST-180',
      barcode: null,
      variantName: 'Hộp 180ml',
      unit: 'hộp',
      attributes: null,
      costPrice: 6000,
      salePrice: 9000,
      minimumStock: 5,
      stockQuantity: 30
    },
    {
      productVariantId: 12,
      sku: 'ST-1L',
      barcode: '893555',
      variantName: 'Hộp 1 lít',
      unit: 'hộp',
      attributes: { volume_ml: 1000 },
      costPrice: 25000,
      salePrice: 32000,
      minimumStock: 12,
      stockQuantity: 10
    }
  ],
  images: [
    { id: 1, fileName: 'a.jpg', url: 'a.jpg', isPrimary: false, fileSize: 2048 },
    { id: 2, fileName: 'b.jpg', url: 'b.jpg', isPrimary: true, fileSize: 4096 }
  ]
}

const ok = (data: ProductDetail) => Promise.resolve({ data: { data } })
const httpError = (status: number) =>
  new AxiosError('lỗi', String(status), undefined, undefined, {
    status,
    statusText: '',
    headers: {},
    config: { headers: new AxiosHeaders() },
    data: { message: status === 404 ? 'Không tìm thấy sản phẩm' : 'Máy chủ lỗi' }
  })

const panel: AssistantPanelApi = {
  open: false,
  toggle: vi.fn(),
  close: vi.fn(),
  openWith: vi.fn(),
  openWithDraft: vi.fn()
}

const renderAt = (path = '/products/9') =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <ConfirmProvider>
          <AssistantPanelContext.Provider value={panel}>
            <Routes>
              <Route path='/products' element={<p>Danh sách sản phẩm</p>} />
              <Route path='/products/:id' element={<ProductDetailPage />} />
            </Routes>
          </AssistantPanelContext.Provider>
        </ConfirmProvider>
      </ToastProvider>
    </MemoryRouter>
  )

beforeEach(() => {
  vi.clearAllMocks()
  roles = ['OWNER']
  getDetail.mockImplementation(() => ok(product))
})

it('shows the product as a page: name, stock badge, variants with prices and the stock summary', async () => {
  renderAt()
  expect(await screen.findByRole('heading', { name: /Sữa tươi/ })).toBeInTheDocument()
  expect(getDetail).toHaveBeenCalledWith(9)
  // Một biến thể dưới mức tồn tối thiểu (10 < 12) → Sắp hết
  expect(screen.getByText('Sắp hết')).toBeInTheDocument()
  expect(screen.getByText('Hộp giấy tiệt trùng')).toBeInTheDocument()

  const variants = screen.getByRole('table')
  expect(within(variants).getByText('ST-1L')).toHaveClass('sb-mono')
  expect(within(variants).getByText('893555')).toHaveClass('sb-mono')
  expect(within(variants).getByText('Chưa có barcode')).toBeInTheDocument()
  expect(within(variants).getByRole('columnheader', { name: 'Thuộc tính' })).toBeInTheDocument()
  expect(within(variants).getByTitle('volume_ml: 1000')).toHaveTextContent('volume_ml')
  expect(within(variants).getByTitle('volume_ml: 1000')).toHaveTextContent('1000')
  expect(within(variants).getByText('Chưa có thuộc tính')).toBeInTheDocument()
  expect(within(variants).getByTitle('32.000 đ')).toHaveClass('sb-money')
  expect(within(variants).getByRole('columnheader', { name: 'Tồn tối thiểu' })).toBeInTheDocument()

  // Cột phải: tổng tồn và giá trị tồn = 30 × 6.000 + 10 × 25.000 = 430.000 đ
  expect(screen.getByTitle('430.000 đ')).toBeInTheDocument()
  expect(screen.getByText('1 biến thể dưới mức tối thiểu')).toBeInTheDocument()
})

it('"Hỏi trợ lý về sản phẩm này" opens the assistant panel with this product as context', async () => {
  renderAt()
  await userEvent.click(await screen.findByRole('button', { name: 'Hỏi trợ lý về sản phẩm này' }))
  expect(panel.openWith).toHaveBeenCalledWith([{ id: 9, name: 'Sữa tươi' }])
})

it('a writer edits from the header and deleting goes back to the list', async () => {
  removeProduct.mockResolvedValue({ data: { message: 'Đã xóa sản phẩm' } })
  renderAt()
  await userEvent.click(await screen.findByRole('button', { name: 'Sửa' }))
  expect(await screen.findByRole('dialog', { name: 'Cập nhật sản phẩm' })).toBeInTheDocument()
  await userEvent.keyboard('{Escape}')
  await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Cập nhật sản phẩm' })).toBeNull())

  await userEvent.click(screen.getByRole('button', { name: 'Xóa sản phẩm' }))
  const confirm = await screen.findByRole('dialog', { name: 'Xóa sản phẩm Sữa tươi?' })
  await userEvent.click(within(confirm).getByRole('button', { name: 'Xóa sản phẩm' }))
  await waitFor(() => expect(removeProduct).toHaveBeenCalledWith(9))
  expect(await screen.findByText('Danh sách sản phẩm')).toBeInTheDocument()
})

it('read-only roles see the product and can ask the assistant, but cannot edit or delete', async () => {
  roles = ['ACCOUNTANT']
  renderAt()
  await screen.findByRole('heading', { name: /Sữa tươi/ })
  expect(screen.getByRole('button', { name: 'Hỏi trợ lý về sản phẩm này' })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Sửa' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Xóa sản phẩm' })).toBeNull()
})

it('the Biến thể tab shows only the variants; images open the viewer with the primary image first', async () => {
  renderAt()
  await screen.findByRole('heading', { name: /Sữa tươi/ })
  await userEvent.click(screen.getAllByRole('button', { name: 'Xem ảnh lớn' })[0])
  expect(screen.getByRole('dialog', { name: 'Xem ảnh' })).toBeInTheDocument()
  expect(screen.getByText('1/2')).toBeInTheDocument()
  await userEvent.keyboard('{Escape}')
  await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Xem ảnh' })).toBeNull())

  await userEvent.click(screen.getByRole('tab', { name: /Biến thể/ }))
  expect(screen.getByRole('table')).toBeInTheDocument()
  expect(screen.queryByText('Hộp giấy tiệt trùng')).toBeNull()
})

it('shows an empty state when the product has no images', async () => {
  getDetail.mockImplementation(() => ok({ ...product, images: [] }))
  renderAt()
  expect(await screen.findByText('Sản phẩm chưa có hình ảnh')).toBeInTheDocument()
})

it('an unknown product shows not found with a way back; other errors offer retry', async () => {
  getDetail.mockImplementation(() => Promise.reject(httpError(404)))
  const { unmount } = renderAt('/products/999')
  expect(await screen.findByText('Không tìm thấy sản phẩm')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Về danh sách sản phẩm' }))
  expect(screen.getByText('Danh sách sản phẩm')).toBeInTheDocument()
  unmount()

  getDetail.mockImplementation(() => ok(product))
  getDetail.mockImplementationOnce(() => Promise.reject(httpError(500)))
  renderAt()
  expect(await screen.findByText('Máy chủ lỗi')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
  expect(await screen.findByRole('heading', { name: /Sữa tươi/ })).toBeInTheDocument()
})

it('a non-numeric id is not found without calling the API', async () => {
  renderAt('/products/abc')
  expect(await screen.findByText('Không tìm thấy sản phẩm')).toBeInTheDocument()
  expect(getDetail).not.toHaveBeenCalled()
})
