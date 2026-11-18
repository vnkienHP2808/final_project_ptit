import { groupCitations } from './assistant.util'

it('numbers citations in the order the answer cites them, uncited sources last (feedback 16/11)', () => {
  const cite = (label: string, doc: string) => ({
    chunk_id: label,
    document_number: doc,
    structure_path: 'Điều 1',
    quote: 'q ' + label,
    label
  })
  const groups = groupCitations([cite('C7', 'A'), cite('C12', 'B'), cite('C9', 'C')], 'x [C12] y [C7] z [C12]')
  expect(groups.map((g) => [g.label, g.n])).toEqual([
    ['C12', 1],
    ['C7', 2],
    ['C9', 3]
  ])
})

it('addressText puts the remembered address into fixed texts', async () => {
  const { addressText } = await import('./assistant.util')
  expect(addressText('Anh/chị trả lời; em ghi nhận cho anh/chị.', { user: 'bố' })).toBe(
    'Bố trả lời; em ghi nhận cho bố.'
  )
  expect(addressText('Anh/chị trả lời.', { user: 'anh/chị' })).toBe('Anh/chị trả lời.')
  expect(addressText('Anh/chị trả lời.', null)).toBe('Anh/chị trả lời.')
})
