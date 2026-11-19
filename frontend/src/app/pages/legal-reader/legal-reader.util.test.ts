import { findLinks, findMatches, fold, pieces, splitLines, titleWithoutType } from './legal-reader.util'

const PATHS = new Set(['Điều 1', 'Điều 3', 'Điều 9a'])
const REFS = { '126/2020/NĐ-CP': 'd-126', '113/VBHN-VPQH': 'd-113' }

describe('splitLines', () => {
  it('tách tiêu đề Điều, Khoản, Điểm và giữ vị trí trong chuỗi gốc', () => {
    const content = 'Điều 3. Thuế suất\n1. Thuế suất 10%.\na) Hàng hóa;\nb1) Khoản chi;\nĐoạn thường'
    const lines = splitLines(content, true)
    expect(lines.map((l) => l.kind)).toEqual(['heading', 'clause', 'point', 'point', 'para'])
    for (const l of lines) expect(content.slice(l.start, l.start + l.text.length)).toBe(l.text)
  })

  it('văn bản không có Điều thì dòng đầu là đoạn thường', () => {
    expect(splitLines('Kính gửi: Thuế tỉnh\n1. Nội dung', false).map((l) => l.kind)).toEqual(['para', 'clause'])
  })
})

describe('findMatches', () => {
  it('không phân biệt dấu và hoa thường, vị trí khớp chuỗi gốc', () => {
    const text = 'Thuế GTGT và thuế giá trị gia tăng'
    const found = findMatches(text, 'THUE')
    expect(found).toHaveLength(2)
    expect(text.slice(...found[1])).toBe('thuế')
    expect(findMatches(text, 'd')).toEqual([])
    expect(fold('Đường')).toHaveLength('Đường'.length)
  })
})

describe('findLinks', () => {
  const links = (text: string) =>
    findLinks(text, PATHS, REFS, '67/2025/QH15').map((l) => [text.slice(l.start, l.end), l.link.kind])

  it('gắn link nội bộ khi là văn bản này hoặc không nhắc văn bản khác', () => {
    expect(links('Theo quy định tại khoản 2 Điều 3 Luật này.')).toEqual([['khoản 2 Điều 3', 'article']])
    expect(links('Trừ trường hợp nêu tại Điều 1; còn lại')).toEqual([['Điều 1', 'article']])
    expect(links('áp dụng điểm a khoản 1 Điều 9a.')).toEqual([['điểm a khoản 1 Điều 9a', 'article']])
  })

  it('không gắn link nội bộ khi dẫn chiếu sang văn bản khác hoặc Điều không có trong văn bản', () => {
    expect(links('quy định tại Điều 3 của Luật Quản lý thuế.')).toEqual([])
    expect(links('theo Điều 1 Nghị định số 126/2020/NĐ-CP.')).toEqual([['126/2020/NĐ-CP', 'document']])
    expect(links('xem Điều 5.')).toEqual([])
  })

  it('số hiệu có trong kho thành link sang văn bản đó, trừ chính văn bản đang đọc', () => {
    expect(links('Văn bản hợp nhất 113/VBHN-VPQH và 67/2025/QH15')).toEqual([['113/VBHN-VPQH', 'document']])
    expect(links('số 999/2020/NĐ-CP')).toEqual([])
  })
})

describe('pieces', () => {
  it('cắt theo ranh giới link và vùng tô', () => {
    const out = pieces(
      'abcdef',
      [{ start: 1, end: 3, link: { kind: 'article', path: 'Điều 1' } }],
      [{ start: 2, end: 5, mark: 'match' }]
    )
    expect(out.map((p) => [p.text, !!p.link, p.marks.join()])).toEqual([
      ['a', false, ''],
      ['b', true, ''],
      ['c', true, 'match'],
      ['de', false, 'match'],
      ['f', false, '']
    ])
  })
})

it('titleWithoutType bỏ tên loại văn bản ở đầu', () => {
  expect(titleWithoutType('Nghị định quy định chi tiết', 'Nghị định')).toBe('quy định chi tiết')
  expect(titleWithoutType('Về hóa đơn điện tử', 'Công văn')).toBe('Về hóa đơn điện tử')
})
