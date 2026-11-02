import { act, renderHook } from '@testing-library/react'
import useRememberedState, { __resetRememberedState } from './useRememberedState'

afterEach(() => __resetRememberedState())

it('keeps the last value for a key after the component unmounts (back from a detail page keeps the filters)', () => {
  const first = renderHook(() => useRememberedState('products.search', ''))
  act(() => first.result.current[1]('sữa'))
  first.unmount()
  const again = renderHook(() => useRememberedState('products.search', ''))
  expect(again.result.current[0]).toBe('sữa')
  // Khóa khác không bị ảnh hưởng
  expect(renderHook(() => useRememberedState('customers.search', '')).result.current[0]).toBe('')
})
