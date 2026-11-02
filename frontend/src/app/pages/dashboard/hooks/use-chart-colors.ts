import { useEffect, useState } from 'react'

// Token design system dùng cho biểu đồ; giá trị dự phòng là màu giao diện sáng khi trình duyệt chưa có CSS (test, SSR)
const CHART_TOKENS = {
  revenue: ['--blue-600', '#2456e0'],
  profit: ['--status-success-fg', '#047857'],
  reference: ['--slate-400', '#94a3b8'],
  grid: ['--border-subtle', '#eaeff5'],
  axisText: ['--text-muted', '#64748b'],
  tooltipBg: ['--surface-card', '#ffffff'],
  tooltipText: ['--text-strong', '#0f172a']
} as const

type ChartColors = Record<keyof typeof CHART_TOKENS, string>

const readChartColors = (): ChartColors => {
  const style = getComputedStyle(document.documentElement)
  const entries = Object.entries(CHART_TOKENS).map(([key, [name, fallback]]) => [
    key,
    style.getPropertyValue(name).trim() || fallback
  ])
  return Object.fromEntries(entries) as ChartColors
}

// recharts vẽ SVG bằng thuộc tính màu cụ thể nên đọc giá trị CSS var lúc render,
// và đọc lại khi <html data-theme> đổi (giao diện sáng/tối)
const useChartColors = (): ChartColors => {
  const [colors, setColors] = useState(readChartColors)

  useEffect(() => {
    const observer = new MutationObserver(() => setColors(readChartColors()))
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => observer.disconnect()
  }, [])

  return colors
}

export type { ChartColors }
export default useChartColors
