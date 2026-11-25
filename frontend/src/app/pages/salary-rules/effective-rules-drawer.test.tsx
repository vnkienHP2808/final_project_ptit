import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs from 'dayjs'
import EffectiveRulesDrawer from './components/effective-rules-drawer'

const getEffective = vi.fn()
vi.mock('@/shared/services/salary-rule.service', () => ({
  default: { getEffective: (d: string) => getEffective(d) }
}))
vi.mock('@/shared/services/tax-policy.service', () => ({
  default: { getEffective: () => Promise.resolve({ data: { data: null } }) }
}))

beforeEach(() => getEffective.mockResolvedValue({ data: { data: [] } }))

it('a mistyped date shows the date being viewed again and says why (review Đợt 4 #2)', async () => {
  render(<EffectiveRulesDrawer open onClose={() => {}} />)
  const input = screen.getByLabelText(/^Chọn ngày tính lương/)
  const today = dayjs().format('DD/MM/YYYY')
  expect(input).toHaveValue(today)
  await userEvent.clear(input)
  await userEvent.type(input, '31/06/2026')
  await userEvent.tab()
  // Ô hiện lại ngày đang xem để khớp với danh sách quy tắc bên dưới
  expect(input).toHaveValue(today)
  expect(screen.getByText('Ngày không hợp lệ, nhập theo dạng DD/MM/YYYY')).toBeInTheDocument()
  expect(getEffective).toHaveBeenLastCalledWith(dayjs().format('YYYY-MM-DD'))
})
