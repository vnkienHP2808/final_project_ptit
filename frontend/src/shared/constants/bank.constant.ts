// Mã BIN NAPAS của các ngân hàng phổ biến, dùng gợi ý khi cấu hình tài khoản nhận tiền.
// Ngân hàng chưa có trong danh sách vẫn nhập mã BIN 6 số trực tiếp được.
interface BankInfo {
  bin: string
  name: string
}

const BANKS: BankInfo[] = [
  { bin: '970400', name: 'Saigonbank' },
  { bin: '970403', name: 'Sacombank' },
  { bin: '970405', name: 'Agribank' },
  { bin: '970406', name: 'DongA Bank' },
  { bin: '970407', name: 'Techcombank' },
  { bin: '970408', name: 'GPBank' },
  { bin: '970409', name: 'Bac A Bank' },
  { bin: '970412', name: 'PVcomBank' },
  { bin: '970414', name: 'OceanBank' },
  { bin: '970415', name: 'VietinBank' },
  { bin: '970416', name: 'ACB' },
  { bin: '970418', name: 'BIDV' },
  { bin: '970419', name: 'NCB' },
  { bin: '970422', name: 'MB Bank' },
  { bin: '970423', name: 'TPBank' },
  { bin: '970425', name: 'ABBank' },
  { bin: '970426', name: 'MSB' },
  { bin: '970427', name: 'VietABank' },
  { bin: '970428', name: 'Nam A Bank' },
  { bin: '970429', name: 'SCB' },
  { bin: '970430', name: 'PGBank' },
  { bin: '970431', name: 'Eximbank' },
  { bin: '970432', name: 'VPBank' },
  { bin: '970433', name: 'VietBank' },
  { bin: '970436', name: 'Vietcombank' },
  { bin: '970437', name: 'HDBank' },
  { bin: '970438', name: 'BaoViet Bank' },
  { bin: '970440', name: 'SeABank' },
  { bin: '970441', name: 'VIB' },
  { bin: '970443', name: 'SHB' },
  { bin: '970444', name: 'CBBank' },
  { bin: '970446', name: 'Co-opBank' },
  { bin: '970448', name: 'OCB' },
  { bin: '970449', name: 'LPBank' },
  { bin: '970452', name: 'Kienlongbank' },
  { bin: '970454', name: 'BVBank' }
]

const findBankByBin = (bin?: string | null) => BANKS.find((bank) => bank.bin === bin?.trim())

export { BANKS, findBankByBin }
export type { BankInfo }
