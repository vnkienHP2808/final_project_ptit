import type { Dayjs } from 'dayjs'
import type { Matcher } from 'react-day-picker'

/** Ngày bị khóa trên lịch theo minDate/maxDate */
export function disabledDays(minDate?: Dayjs, maxDate?: Dayjs): Matcher[] {
  const m: Matcher[] = []
  if (minDate) m.push({ before: minDate.startOf('day').toDate() })
  if (maxDate) m.push({ after: maxDate.startOf('day').toDate() })
  return m
}

/** Ngày hợp lệ và nằm trong khoảng cho phép */
export function inRange(d: Dayjs, minDate?: Dayjs, maxDate?: Dayjs) {
  return !(minDate && d.isBefore(minDate, 'day')) && !(maxDate && d.isAfter(maxDate, 'day'))
}
