import { act, renderHook } from '@testing-library/react'
import { REVEAL_CPS, REVEAL_MAX_MS, revealSpeed, safeCut, useTextReveal, visiblePart } from './use-text-reveal'

const NL = String.fromCharCode(10)

it('safeCut ends at the end of the word, and at the end of a table row', () => {
  const text = ['Thuế GTGT phải nộp [C12] tháng 9', '| Loại thuế | Số tạm tính |', '| GTGT | 113.753.858 |'].join(NL)
  expect(text.slice(0, safeCut(text, 20))).toBe('Thuế GTGT phải nộp [C12]')
  const inRow = text.indexOf('Số tạm')
  expect(text.slice(0, safeCut(text, inRow))).toBe(text.split(NL).slice(0, 2).join(NL))
  expect(safeCut(text, text.length + 5)).toBe(text.length)
})

it('visiblePart closes an unfinished bold so no asterisks show', () => {
  const text = 'Phải **hạch toán riêng** thuế đầu vào'
  expect(visiblePart(text, 'Phải **hạch'.length)).toBe('Phải **hạch**')
  expect(visiblePart(text, text.length)).toBe(text)
})

it('revealSpeed keeps the base speed for short answers and caps the time of long ones', () => {
  expect(revealSpeed(200)).toBe(REVEAL_CPS)
  expect(2100 / revealSpeed(2100)).toBeCloseTo(REVEAL_MAX_MS / 1000)
})

it('useTextReveal grows with time, finish() shows everything, and inactive shows at once', () => {
  let now = 0
  const frames: FrameRequestCallback[] = []
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation((cb) => frames.push(cb))
  vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => undefined)
  const step = (ms: number) =>
    act(() => {
      now += ms
      frames.splice(0).forEach((cb) => cb(now))
    })
  const text = 'Một hai ba bốn năm sáu bảy tám chín mười '.repeat(10).trim()

  const { result } = renderHook(() => useTextReveal(text, true))
  expect(result.current.shown).toBe('')
  step(0)
  step(1000)
  const partial = result.current.shown.length
  expect(partial).toBeGreaterThan(REVEAL_CPS - 10)
  expect(partial).toBeLessThan(text.length)
  expect(result.current.done).toBe(false)
  act(() => result.current.finish())
  expect(result.current.shown).toBe(text)
  expect(result.current.done).toBe(true)

  const instant = renderHook(() => useTextReveal(text, false))
  expect(instant.result.current.shown).toBe(text)
  vi.restoreAllMocks()
})
