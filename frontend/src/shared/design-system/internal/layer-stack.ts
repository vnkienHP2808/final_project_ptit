// Các lớp nổi đang mở (Dialog, menu, popover…). Phím Esc chỉ đóng lớp trên cùng:
// menu mở trong dialog thì Esc đóng menu trước, dialog còn nguyên.
// "Trên cùng" = lớp được mở sau cùng, theo thứ tự render (cha trước con). Không dùng thứ tự effect
// vì React chạy effect của con trước cha, dialog lồng nhau sẽ bị đảo.
const layers = new Map<symbol, number>()
let counter = 0

export function nextLayerOrder() {
  counter += 1
  return counter
}

export function addLayer(id: symbol, order: number) {
  layers.set(id, order)
}

export function removeLayer(id: symbol) {
  layers.delete(id)
}

export function isTopLayer(id: symbol) {
  const mine = layers.get(id)
  if (mine === undefined) return false
  for (const order of layers.values()) if (order > mine) return false
  return true
}
