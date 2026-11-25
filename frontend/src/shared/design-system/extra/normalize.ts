/** Chuẩn hóa để so khớp tiếng Việt không dấu: "Bánh" ~ "banh", "Đường" ~ "duong" */
export function foldVietnamese(text: string) {
  return text.normalize('NFD').replace(/\p{M}/gu, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase().trim()
}
