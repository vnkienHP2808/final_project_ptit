import dayjs from 'dayjs'
import { parseVnNumber, formatVnNumber, parseVnDate, formatVnDate } from './vn-format'

it.each([
  ['1.250.000', 1250000],
  ['1250000', 1250000],
  ['−1.250.000', -1250000],
  ['-300', -300],
  ['12,5', 12.5],
  ['  42 ', 42],
  ['', null],
  ['   ', null],
  ['abc', null],
  ['1.2.3,4,5', null],
  ['1.2', null],
  ['12.34.567', null],
  ['1,234', null],
  ['-', null],
  [',5', null]
])('parseVnNumber(%j) with 2 decimals', (text, expected) => {
  expect(parseVnNumber(text, { decimals: 2 })).toBe(expected)
})

it('parseVnNumber without decimals rejects a fraction', () => {
  expect(parseVnNumber('12,5')).toBeNull()
  expect(parseVnNumber('12')).toBe(12)
})

it('formatVnNumber', () => {
  expect(formatVnNumber(1250000)).toBe('1.250.000')
  expect(formatVnNumber(-300)).toBe('−300')
  expect(formatVnNumber(12.5, { decimals: 1 })).toBe('12,5')
  expect(formatVnNumber(12, { decimals: 2 })).toBe('12')
  expect(formatVnNumber(null)).toBe('')
  expect(formatVnNumber(Number.NaN)).toBe('')
})

it('parse and format round-trip', () => {
  for (const n of [0, 7, 999, 1000, 1250000, -45000, 3.25]) {
    expect(parseVnNumber(formatVnNumber(n, { decimals: 2 }), { decimals: 2 })).toBe(n)
  }
})

it('parseVnDate / formatVnDate', () => {
  expect(parseVnDate('05/11/2026')?.format('YYYY-MM-DD')).toBe('2026-11-05')
  expect(parseVnDate(' 05/11/2026 ')?.format('YYYY-MM-DD')).toBe('2026-11-05')
  expect(parseVnDate('31/02/2026')).toBeNull()
  expect(parseVnDate('29/02/2024')?.format('YYYY-MM-DD')).toBe('2024-02-29')
  expect(parseVnDate('2026-11-05')).toBeNull()
  expect(parseVnDate('5/11/2026')).toBeNull()
  expect(parseVnDate('')).toBeNull()
  expect(formatVnDate(dayjs('2026-11-05'))).toBe('05/11/2026')
  expect(formatVnDate(null)).toBe('')
})
