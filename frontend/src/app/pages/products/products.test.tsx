import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { ERP_ACTION_EVENT } from '@/app/pages/assistant/components/action-cards/erp-action-event'
import { ConfirmProvider, ToastProvider } from '@/shared/design-system'
import type { Category } from '@/shared/types/category.type'
import type { ProductSummary } from '@/shared/types/product.type'
import ProductsPage from './index'

const removeProduct = vi.fn()
const getDetail = vi.fn()
const removeCategory = vi.fn()
let roles: string[] = ['OWNER']

vi.mock('@/shared/hook/useAuthenHook', () => ({ default: () => ({ user: { roles } }) }))
vi.mock('@/shared/services/product.service', () => ({
  default: {
    remove: (id: number) => removeProduct(id),
    getDetail: (id: number) => getDetail(id)
  }
}))
vi.mock('@/shared/services/category.service', () => ({
  default: { remove: (id: number) => removeCategory(id), create: vi.fn(), update: vi.fn() }
}))
vi.mock('@/shared/services/tax-category.service', () => ({
  default: { getList: () => Promise.resolve({ data: { data: { content: [] } } }) }
}))

const products: ProductSummary[] = [
  {
    productId: 1,
    name: 'Nước suối',
    description: 'Chai nhựa',
    unit: 'chai',
    categoryId: 3,
    categoryName: 'Đồ uống',
    taxName: 'VAT 8%',
    taxRate: 8,
    totalVariant: 2,
    totalQuantity: 120,
    imageUrl: null
  }
]
const categories: Category[] = [
  { id: 3, name: 'Đồ uống', maxDiscountRate: 10, productCount: 4, createdAt: '', updatedAt: '' }
]

const productList = {
  products,
  total: 25,
  page: 0,
  pageSize: 10,
  search: '',
  categoryId: undefined as number | undefined,
  isLoading: false,
  loadError: null as string | null,
  reload: vi.fn(),
  handleSearchChange: vi.fn(),
  handleCategoryChange: vi.fn(),
  handleResetFilters: vi.fn(),
  handlePageChange: vi.fn(),
  goToFirstPage: vi.fn()
}
const categoryOptions = { categories, isLoading: false, loadError: null as string | null, reload: vi.fn() }
const categoryList = {
  categories,
  total: 1,
  page: 0,
  pageSize: 10,
  search: '',
  isLoading: false,
  loadError: null as string | null,
  reload: vi.fn(),
  handleSearchChange: vi.fn(),
  handlePageChange: vi.fn(),
  goToFirstPage: vi.fn()
}

vi.mock('./hooks/use-product-list', () => ({ default: () => productList }))
vi.mock('./hooks/use-product-categories', () => ({ default: () => categoryOptions }))
vi.mock('./hooks/use-category-list', () => ({ default: () => categoryList }))

const LocationProbe = () => {
  const { pathname, search } = useLocation()
  return (
    <>
      <output data-testid='path'>{pathname}</output>
      <output data-testid='search'>{search}</output>
    </>
  )
}

const renderPage = (entry = '/products') =>
  render(
    <MemoryRouter initialEntries={[entry]}>
      <ToastProvider>
        <ConfirmProvider>
          <ProductsPage />
          <LocationProbe />
        </ConfirmProvider>
      </ToastProvider>
    </MemoryRouter>
  )

beforeEach(() => {
  vi.clearAllMocks()
  roles = ['OWNER']
  productList.loadError = null
  productList.search = ''
  productList.categoryId = undefined
})

describe('Products tab', () => {
  it('lists products with an explicit detail action; a writer can add products', async () => {
    renderPage()
    const table = screen.getByRole('table')
    expect(within(table).getByText('Nước suối')).toBeInTheDocument()
    expect(within(table).getByText('Đồ uống')).toBeInTheDocument()
    expect(within(table).getByText('120')).toBeInTheDocument()
    expect(within(table).getByRole('columnheader', { name: 'Thao tác' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Thêm sản phẩm' })).toBeInTheDocument()
    await userEvent.click(within(table).getByRole('button', { name: 'Xem chi tiết' }))
    expect(screen.getByTestId('path')).toHaveTextContent('/products/1')
  })

  it('a writer opens the file import dialog from the header', async () => {
    renderPage()
    await userEvent.click(screen.getByRole('button', { name: 'Nhập từ file' }))
    expect(await screen.findByRole('dialog', { name: 'Nhập sản phẩm từ file' })).toBeInTheDocument()
  })

  it('clicking a product row or pressing Enter on it opens the product page (Đợt 8)', async () => {
    renderPage()
    const row = within(screen.getByRole('table')).getByText('Nước suối').closest('tr')!
    await userEvent.click(row)
    expect(screen.getByTestId('path')).toHaveTextContent('/products/1')
    expect(getDetail).not.toHaveBeenCalled()
  })

  it('is read only for roles without write access, but rows still open the product page', async () => {
    roles = ['ACCOUNTANT']
    renderPage()
    expect(screen.getByText('Bạn đang xem ở chế độ chỉ đọc')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thêm sản phẩm' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Nhập từ file' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Sửa sản phẩm' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Xóa sản phẩm' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Tra cứu POS' })).toBeNull()
    within(screen.getByRole('table')).getByText('Nước suối').closest('tr')!.focus()
    await userEvent.keyboard('{Enter}')
    expect(screen.getByTestId('path')).toHaveTextContent('/products/1')
  })

  it('passes 1-based pages and page size changes to the hook', async () => {
    renderPage()
    await userEvent.click(screen.getByRole('button', { name: 'Trang sau' }))
    expect(productList.handlePageChange).toHaveBeenCalledWith(2, 10)
    await userEvent.selectOptions(screen.getByLabelText('Số dòng mỗi trang'), '50')
    expect(productList.handlePageChange).toHaveBeenLastCalledWith(1, 50)
  })

  it('filters by name and category and resets the filters', async () => {
    productList.search = 'nuoc'
    renderPage()
    await userEvent.type(screen.getByLabelText('Tìm sản phẩm'), 'x')
    expect(productList.handleSearchChange).toHaveBeenLastCalledWith('nuocx')

    await userEvent.click(screen.getByRole('combobox', { name: 'Nhóm sản phẩm' }))
    await userEvent.click(await screen.findByRole('option', { name: 'Đồ uống' }))
    expect(productList.handleCategoryChange).toHaveBeenCalledWith(3)

    expect(screen.getByText('25 sản phẩm')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Xóa lọc' }))
    expect(productList.handleResetFilters).toHaveBeenCalled()
  })

  it('shows the load error with a retry button', async () => {
    productList.loadError = 'Mất kết nối máy chủ'
    renderPage()
    expect(screen.getByText('Không tải được danh sách sản phẩm')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(productList.reload).toHaveBeenCalled()
  })
})

describe('Categories tab', () => {
  it('switches tab through the URL', async () => {
    renderPage()
    await userEvent.click(screen.getByRole('tab', { name: 'Nhóm hàng' }))
    expect(screen.getByTestId('search')).toHaveTextContent('?tab=categories')
    expect(screen.getByRole('button', { name: 'Thêm nhóm hàng' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('tab', { name: 'Sản phẩm' }))
    expect(screen.getByTestId('search')).toBeEmptyDOMElement()
  })

  it('lists categories and deletes one after confirming', async () => {
    removeCategory.mockResolvedValue({ data: { message: 'Đã xóa nhóm hàng' } })
    renderPage('/products?tab=categories')
    const table = screen.getByRole('table')
    expect(within(table).getByText('Đồ uống')).toBeInTheDocument()
    expect(within(table).getByText('10%')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Xóa nhóm hàng' }))
    let dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText('Xóa nhóm hàng "Đồ uống"?')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Hủy' }))
    expect(removeCategory).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Xóa nhóm hàng' }))
    dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Xóa' }))
    await waitFor(() => expect(removeCategory).toHaveBeenCalledWith(3))
    expect(categoryList.reload).toHaveBeenCalled()
    expect(categoryOptions.reload).toHaveBeenCalled()
  })

  it('pages categories with the same 1-based contract', async () => {
    categoryList.total = 30
    renderPage('/products?tab=categories')
    await userEvent.click(screen.getByRole('button', { name: 'Trang sau' }))
    expect(categoryList.handlePageChange).toHaveBeenCalledWith(2, 10)
    await userEvent.selectOptions(screen.getByLabelText('Số dòng mỗi trang'), '20')
    expect(categoryList.handlePageChange).toHaveBeenLastCalledWith(1, 20)
    categoryList.total = 1
  })

  it('hides category write actions for read-only roles', () => {
    roles = ['ACCOUNTANT']
    renderPage('/products?tab=categories')
    expect(screen.getByText('Bạn đang xem ở chế độ chỉ đọc')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thêm nhóm hàng' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Sửa nhóm hàng' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Xóa nhóm hàng' })).toBeNull()
  })
})

it('Trợ lý nhập sản phẩm từ file đính kèm xong thì tải lại danh sách (Đợt 5)', () => {
  renderPage()
  const before = productList.reload.mock.calls.length
  act(() => {
    window.dispatchEvent(new CustomEvent(ERP_ACTION_EVENT, { detail: { kind: 'set_product_tax_category', id: 'a' } }))
  })
  expect(productList.reload).toHaveBeenCalledTimes(before)
  act(() => {
    window.dispatchEvent(new CustomEvent(ERP_ACTION_EVENT, { detail: { kind: 'import_products', id: 'import-1' } }))
  })
  expect(productList.reload).toHaveBeenCalledTimes(before + 1)
})
