import { describe, expect, it } from 'vitest'
import { formatPrice, isPriceInProgress, parsePrice, rowError } from './draft-editor.util'

describe('lỗi theo dòng biến thể', () => {
  it('lỗi của sản phẩm ở dòng đầu, lỗi "Dòng N:" ở đúng dòng N, không lặp ở mọi dòng', () => {
    const error =
      'Thiếu thuế GTGT; Dòng 4: thiếu giá nhập; Dòng 5: thiếu giá nhập; Dòng 5: thiếu giá bán; Dòng 9: trùng SKU; Trùng tên biến thể x'
    const rows = [4, 5, null]
    expect(rowError(error, rows, 0)).toBe(
      'Thiếu thuế GTGT; Dòng 4: thiếu giá nhập; Dòng 9: trùng SKU; Trùng tên biến thể x'
    )
    expect(rowError(error, rows, 1)).toBe('Dòng 5: thiếu giá nhập; Dòng 5: thiếu giá bán')
    expect(rowError(error, rows, 2)).toBeNull()
    expect(rowError('Thiếu thuế GTGT; Dòng 4: thiếu giá nhập', [4], 0)).toBe('Thiếu thuế GTGT; Dòng 4: thiếu giá nhập')
    // "Dòng 40" không phải lỗi của dòng 4
    expect(rowError('Dòng 40: thiếu giá bán', [4, 40], 0)).toBeNull()
  })
})

describe('giá trong bảng sửa', () => {
  it('số hiện trong ô đọc lại đúng số đó, kể cả giá âm (dấu trừ "−" của formatVnNumber)', () => {
    for (const value of [28000, 1200000, 2.55, 0.5, -5000, -2.55]) {
      expect(parsePrice(formatPrice(value))).toBe(value)
    }
    expect(formatPrice(-5000)).toBe('−5.000')
  })

  it('chữ đang gõ dở của số hàng nghìn ("1.200.", "1.200.0") là đang gõ, không phải chữ sai', () => {
    for (const text of ['1.200.', '1.200.0', '1.200.00', '1,200,', '−1.200.', '12.500.']) {
      expect(parsePrice(text)).toBeNull()
      expect(isPriceInProgress(text)).toBe(true)
    }
    for (const text of ['abc', '1.2.3', '1..2', '1.200.0000', '']) {
      expect(isPriceInProgress(text)).toBe(false)
    }
  })
})
