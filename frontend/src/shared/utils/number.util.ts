const formatNumber = (value: number) => {
  return value.toLocaleString('vi-VN')
}

const formatCurrency = (value: number) => {
  return `${value.toLocaleString('vi-VN')} đ`
}

export { formatNumber, formatCurrency }
