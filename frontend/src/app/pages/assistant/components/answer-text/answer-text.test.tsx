import { render, screen, within } from '@testing-library/react'
import AnswerText from '.'

it('renders the summary table the answer starts with (feedback 16/11)', () => {
  const text = [
    '**Tạm tính quý 3/2026 theo số liệu trên hệ thống**.',
    '',
    '| Loại thuế | Số tạm tính | Hạn nộp |',
    '|---|---|---|',
    '| Thuế GTGT | 138.753.858 đồng | tháng 9/2026: 20/10/2026 (khai theo tháng) |',
    '',
    'Giải thích [C1]'
  ].join('\n')
  render(<AnswerText text={text} citations={[]} onCitation={() => {}} />)
  const table = screen.getByRole('table')
  expect(
    within(table)
      .getAllByRole('columnheader')
      .map((c) => c.textContent)
  ).toEqual(['Loại thuế', 'Số tạm tính', 'Hạn nộp'])
  expect(within(table).getByText('138.753.858 đồng')).toBeInTheDocument()
  expect(screen.queryByText(/\|---/)).toBeNull()
})
