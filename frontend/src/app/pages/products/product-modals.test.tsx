import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ProductDetail } from '@/shared/types/product.type'
import ProductDetailModal from './components/product-detail-modal'
import ProductPosLookupModal from './components/product-pos-lookup-modal'

const getVariantPos = vi.fn()
vi.mock('@/shared/services/product.service', () => ({
  default: { getVariantPos: (keysearch: string) => getVariantPos(keysearch) }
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
      minimumStock: 2,
      stockQuantity: 10
    }
  ],
  images: [
    { id: 1, fileName: 'a.jpg', url: 'a.jpg', isPrimary: false, fileSize: 2048 },
    { id: 2, fileName: 'b.jpg', url: 'b.jpg', isPrimary: true, fileSize: 4096 }
  ]
}

beforeEach(() => vi.clearAllMocks())

describe('ProductDetailModal', () => {
  it('shows the product, its variants and prices', () => {
    render(<ProductDetailModal product={product} onCancel={vi.fn()} />)
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getAllByText('Sữa tươi').length).toBeGreaterThan(0)
    expect(within(dialog).getByText('Hộp giấy tiệt trùng')).toBeInTheDocument()
    expect(within(dialog).getByText('ST-1L')).toHaveClass('sb-mono')
    expect(within(dialog).getByText('893555')).toHaveClass('sb-mono')
    expect(within(dialog).getByText('Chưa có barcode')).toBeInTheDocument()
    expect(within(dialog).getByText('volume_ml: 1000')).toBeInTheDocument()
    // Giá dạng Money: số và đơn vị tách riêng, title là chuỗi đầy đủ
    expect(within(dialog).getByTitle('32.000 đ')).toHaveClass('sb-money')
  })

  it('opens the image viewer and Escape only closes the viewer', async () => {
    const onCancel = vi.fn()
    render(<ProductDetailModal product={product} onCancel={onCancel} />)
    await userEvent.click(screen.getAllByRole('button', { name: 'Xem ảnh lớn' })[0])
    expect(screen.getByRole('dialog', { name: 'Xem ảnh' })).toBeInTheDocument()
    // Ảnh đại diện hiện trước
    expect(screen.getByText('1/2')).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Xem ảnh' })).toBeNull())
    expect(onCancel).not.toHaveBeenCalled()
    await userEvent.keyboard('{Escape}')
    expect(onCancel).toHaveBeenCalled()
  })

  it('shows an empty state when there are no images', () => {
    render(<ProductDetailModal product={{ ...product, images: [] }} onCancel={vi.fn()} />)
    expect(screen.getByText('Sản phẩm chưa có hình ảnh')).toBeInTheDocument()
  })

  it('renders nothing when closed', () => {
    render(<ProductDetailModal product={null} onCancel={vi.fn()} />)
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})

describe('ProductPosLookupModal', () => {
  it('looks up a barcode on Enter and shows name and price', async () => {
    getVariantPos.mockResolvedValue({
      data: {
        data: {
          id: 12,
          sku: 'ST-1L',
          barcode: '893555',
          variantName: 'Hộp 1 lít',
          salePrice: 32000,
          unit: 'hộp',
          maxDiscountRate: null,
          taxRate: 8
        }
      }
    })
    render(<ProductPosLookupModal open onCancel={vi.fn()} />)
    const input = screen.getByLabelText('Mã vạch')
    await waitFor(() => expect(input).toHaveFocus())
    await userEvent.type(input, ' 893555 {Enter}')
    expect(getVariantPos).toHaveBeenCalledWith('893555')
    expect(await screen.findByText('Hộp 1 lít')).toBeInTheDocument()
    expect(screen.getByTitle('32.000 đ')).toBeInTheDocument()
    expect(screen.getByText('Không giới hạn')).toBeInTheDocument()
    expect(screen.getByText('8%')).toBeInTheDocument()
  })

  it('asks for a barcode when the box is empty and shows API errors', async () => {
    render(<ProductPosLookupModal open onCancel={vi.fn()} />)
    await userEvent.click(screen.getByRole('button', { name: 'Tìm' }))
    expect(await screen.findByText('Vui lòng nhập hoặc quét mã vạch')).toBeInTheDocument()
    expect(getVariantPos).not.toHaveBeenCalled()

    getVariantPos.mockRejectedValue(new Error('network'))
    await userEvent.type(screen.getByLabelText('Mã vạch'), '000{Enter}')
    expect(await screen.findByText('Có lỗi xảy ra. Vui lòng thử lại.')).toBeInTheDocument()
  })

  it('closes with the Đóng button', async () => {
    const onCancel = vi.fn()
    render(<ProductPosLookupModal open onCancel={onCancel} />)
    const closeButtons = screen.getAllByRole('button', { name: 'Đóng' })
    const footerClose = closeButtons[closeButtons.length - 1]
    await userEvent.click(footerClose)
    expect(onCancel).toHaveBeenCalled()
  })
})
