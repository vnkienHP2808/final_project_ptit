import {
  FILL_LEAD,
  buildFillTemplate,
  groupByDocument,
  groupByTopic,
  splitClarification,
  stripEmptyFill,
  topicShort
} from './answer-groups'

// Chuỗi thật AI gửi (period_tax.period_clarification, lượt quý 3 ngày 16/11)
const PERIOD_CLARIFICATION =
  'Để tính chính xác hơn, anh/chị có thể bổ sung:\n' +
  '- Loại hình doanh nghiệp và ngành nghề (chọn "Đổi" trên thanh ngữ cảnh để lưu cho các câu sau);\n' +
  '- Thuế GTGT: thuế GTGT đầu vào của hóa đơn mua dịch vụ và chi phí khác không nhập qua phiếu nhập hàng (điện, nước, thuê mặt bằng, vận chuyển…) trong kỳ;\n' +
  '- Thuế GTGT: số thuế GTGT còn được khấu trừ chuyển từ kỳ trước (nếu có);\n' +
  '- Thuế TNCN: số thuế TNCN đã khấu trừ khi trả các khoản thu nhập khác ngoài bảng lương trong kỳ (nếu có);\n' +
  '- Thuế TNDN: số BHXH, BHYT, BHTN doanh nghiệp đóng quý 3/2026 (lương đóng bảo hiểm trên hệ thống: 410.000.000 đồng).'

it('groupByTopic gathers lines under their tax prefix in order of first appearance', () => {
  expect(
    groupByTopic([
      'Thuế GTGT: 15 phiếu nhập được khấu trừ.',
      'Thuế TNDN: doanh thu lấy từ hóa đơn.',
      'Thuế GTGT: 1 phiếu không.'
    ])
  ).toEqual([
    { topic: 'Thuế GTGT', items: ['15 phiếu nhập được khấu trừ.', '1 phiếu không.'] },
    { topic: 'Thuế TNDN', items: ['Doanh thu lấy từ hóa đơn.'] }
  ])
})

it('groupByTopic keeps a plain list when no line has a prefix', () => {
  const lines = ['Chưa xét trường hợp tài sản cố định dùng chung.', 'Áp dụng đến 31/12/2026.']
  expect(groupByTopic(lines)).toEqual([{ topic: null, items: lines }])
  expect(groupByTopic([])).toEqual([])
})

it('groupByTopic puts unprefixed lines in their own group where they first appear', () => {
  expect(groupByTopic(['Thuế TNCN: khai theo quý.', 'Số liệu đến 30/09.', 'Thuế TNCN: hạn 31/10.'])).toEqual([
    { topic: 'Thuế TNCN', items: ['Khai theo quý.', 'Hạn 31/10.'] },
    { topic: null, items: ['Số liệu đến 30/09.'] }
  ])
  // "Thuế suất:" không phải tiền tố loại thuế
  expect(groupByTopic(['Thuế suất: 20%.'])).toEqual([{ topic: null, items: ['Thuế suất: 20%.'] }])
})

it('topicShort drops the word "Thuế"', () => {
  expect(topicShort('Thuế GTGT')).toBe('GTGT')
  expect(topicShort('Khác')).toBe('Khác')
})

it('splitClarification returns the lead and items without trailing punctuation', () => {
  const parts = splitClarification(PERIOD_CLARIFICATION)
  expect(parts?.lead).toBe('Để tính chính xác hơn, anh/chị có thể bổ sung:')
  expect(parts?.items).toHaveLength(5)
  expect(parts?.items[2]).toBe('Thuế GTGT: số thuế GTGT còn được khấu trừ chuyển từ kỳ trước (nếu có)')
  expect(parts?.items[4]).toMatch(/410\.000\.000 đồng\)$/)
  expect(splitClarification('Doanh nghiệp của anh/chị nộp thuế GTGT theo phương pháp nào?')).toBeNull()
})

it('buildFillTemplate lists the tax items to fill, without examples in brackets', () => {
  expect(buildFillTemplate(PERIOD_CLARIFICATION)).toBe(
    FILL_LEAD +
      '\n- Thuế GTGT: thuế GTGT đầu vào của hóa đơn mua dịch vụ và chi phí khác không nhập qua phiếu nhập hàng trong kỳ: ' +
      '\n- Thuế GTGT: số thuế GTGT còn được khấu trừ chuyển từ kỳ trước: ' +
      '\n- Thuế TNCN: số thuế TNCN đã khấu trừ khi trả các khoản thu nhập khác ngoài bảng lương trong kỳ: ' +
      '\n- Thuế TNDN: số BHXH, BHYT, BHTN doanh nghiệp đóng quý 3/2026: '
  )
  // Đuôi nói mục đích không cần trong dòng điền số
  expect(buildFillTemplate('Cần:\n- Thuế TNDN: tổng doanh thu năm 2025 (chưa gồm VAT), để chọn đúng thuế suất.')).toBe(
    `${FILL_LEAD}\n- Thuế TNDN: tổng doanh thu năm 2025: `
  )
  expect(buildFillTemplate('Doanh nghiệp nộp theo phương pháp nào?')).toBeNull()
  expect(buildFillTemplate('Cần bổ sung:\n- Loại hình doanh nghiệp;\n- Ngành nghề.')).toBeNull()
})

it('stripEmptyFill keeps the filled lines of a template and leaves other text alone', () => {
  const filled = `${FILL_LEAD}\n- Thuế GTGT: thuế đầu vào trong kỳ: 25 triệu\n- Thuế GTGT: số chuyển từ kỳ trước: \n- Thuế TNCN: ngoài bảng lương:`
  expect(stripEmptyFill(filled)).toBe(`${FILL_LEAD}\n- Thuế GTGT: thuế đầu vào trong kỳ: 25 triệu`)
  expect(stripEmptyFill(`${FILL_LEAD}\n- Thuế GTGT: thuế đầu vào: \n- Thuế TNCN: ngoài bảng lương: `)).toBe('')
  expect(stripEmptyFill('Thuế GTGT tháng 9 là bao nhiêu?')).toBe('Thuế GTGT tháng 9 là bao nhiêu?')
  // Người dùng viết thêm một câu dưới mẫu: câu đó được giữ
  expect(stripEmptyFill(`${FILL_LEAD}\n- Thuế GTGT: thuế đầu vào: \nKhông có số chuyển kỳ trước.`)).toBe(
    `${FILL_LEAD}\nKhông có số chuyển kỳ trước.`
  )
})

it('groupByDocument merges articles of one document, ordered by citation number', () => {
  const items = [
    { n: 1, document: '114/VBHN-VPQH', location: 'Điều 11' },
    { n: 6, document: '113/VBHN-VPQH', location: 'Điều 10' },
    { n: 5, document: '113/VBHN-VPQH', location: 'Điều 7' },
    { n: 2, document: '89/2026/TT-BTC', location: 'Điều 19' }
  ]
  const groups = groupByDocument(items)
  expect(groups.map((g) => g.document)).toEqual(['114/VBHN-VPQH', '89/2026/TT-BTC', '113/VBHN-VPQH'])
  expect(groups[2].items.map((i) => i.location)).toEqual(['Điều 7', 'Điều 10'])
})
