// Sample data for the SmallBiz web-app UI kit. Values are illustrative.
window.SB_DATA = {
  company: { name: 'Siêu thị Minh Anh', type: 'Công ty TNHH · Bán lẻ tổng hợp', taxMethod: 'Khấu trừ', period: 'Kê khai theo quý' },
  users: {
    OWNER: { name: 'Nguyễn Minh Anh', role: 'Chủ doanh nghiệp' },
    ACCOUNTANT: { name: 'Trần Thu Hà', role: 'Kế toán' },
    SALES_STAFF: { name: 'Lê Văn Phúc', role: 'Nhân viên bán hàng' },
    WAREHOUSE_STAFF: { name: 'Phạm Quốc Bảo', role: 'Nhân viên kho' }
  },
  products: [
    { id: 101, name: 'Sữa tươi Vinamilk không đường 1L', sku: 'VNM-ST-1L', barcode: '8934673102151', cat: 'Sữa & chế phẩm', vat: 8, vatName: 'Giảm thuế GTGT', price: 32000, cost: 27500, stock: 146, unit: 'hộp', variants: 2, desc: 'Sữa tươi tiệt trùng, hộp giấy 1 lít.' },
    { id: 102, name: 'Nước mắm Nam Ngư 500ml', sku: 'NN-500', barcode: '8936017360245', cat: 'Gia vị', vat: 10, vatName: 'Thuế suất phổ thông', price: 41500, cost: 35200, stock: 8, unit: 'chai', variants: 1, desc: 'Nước mắm cá cơm, chai nhựa 500ml.' },
    { id: 103, name: 'Gạo ST25 túi 5kg', sku: 'G-ST25-5', barcode: '8938505970016', cat: 'Gạo & ngũ cốc', vat: 5, vatName: 'Thuế suất 5%', price: 185000, cost: 162000, stock: 0, unit: 'túi', variants: 2, desc: 'Gạo thơm ST25 Sóc Trăng.' },
    { id: 104, name: 'Mì Hảo Hảo tôm chua cay', sku: 'HH-TCC-75', barcode: '8934563138165', cat: 'Thực phẩm khô', vat: 8, vatName: 'Giảm thuế GTGT', price: 4500, cost: 3600, stock: 1240, unit: 'gói', variants: 3, desc: 'Gói 75g, thùng 30 gói.' },
    { id: 105, name: 'Nước giặt OMO Matic 3,6kg', sku: 'OMO-MT-36', barcode: '8934868143826', cat: 'Hóa phẩm', vat: 10, vatName: 'Thuế suất phổ thông', price: 189000, cost: 158000, stock: 34, unit: 'túi', variants: 1, desc: 'Nước giặt cửa trước.' },
    { id: 106, name: 'Dầu ăn Neptune Gold 1L', sku: 'NEP-G-1L', barcode: '8934988010015', cat: 'Gia vị', vat: 8, vatName: 'Giảm thuế GTGT', price: 62000, cost: 54000, stock: 57, unit: 'chai', variants: 2, desc: 'Dầu ăn cao cấp.' },
    { id: 107, name: 'Bánh mì sandwich Kinh Đô', sku: 'KD-SW-250', barcode: '8934680012345', cat: 'Bánh kẹo', vat: 8, vatName: 'Giảm thuế GTGT', price: 21000, cost: 17000, stock: 6, unit: 'gói', variants: 1, desc: 'Gói 250g.' },
    { id: 108, name: 'Trứng gà Ba Huân hộp 10', sku: 'BH-TG-10', barcode: '8936041910016', cat: 'Thực phẩm tươi', vat: 0, vatName: 'Không chịu thuế', price: 34000, cost: 29000, stock: 88, unit: 'hộp', variants: 1, desc: 'Trứng gà sạch.' }
  ],
  variants: {
    101: [{ id: 1, name: 'Hộp 1L', sku: 'VNM-ST-1L', barcode: '8934673102151', price: 32000, stock: 120 }, { id: 2, name: 'Lốc 4 hộp 1L', sku: 'VNM-ST-1L-L4', barcode: '8934673102168', price: 124000, stock: 26 }]
  },
  invoices: [
    { id: 'HD-2026-00412', time: '2026-10-28T09:41:00', customer: 'Khách lẻ', items: 3, total: 250000, method: 'TRANSFER', status: 'COMPLETED', staff: 'Lê Văn Phúc' },
    { id: 'HD-2026-00411', time: '2026-10-28T09:32:00', customer: 'Chị Hoa (0912 345 678)', items: 12, total: 1236300, method: 'CASH', status: 'COMPLETED', staff: 'Lê Văn Phúc' },
    { id: 'HD-2026-00410', time: '2026-10-28T09:18:00', customer: 'Khách lẻ', items: 2, total: 82000, method: 'TRANSFER', status: 'DRAFT', staff: 'Lê Văn Phúc' },
    { id: 'HD-2026-00409', time: '2026-10-28T08:55:00', customer: 'Quán cơm Bà Tư', items: 20, total: 3480000, method: 'TRANSFER', status: 'COMPLETED', staff: 'Nguyễn Minh Anh' },
    { id: 'HD-2026-00408', time: '2026-10-28T08:20:00', customer: 'Khách lẻ', items: 1, total: 32000, method: 'CASH', status: 'CANCELLED', staff: 'Lê Văn Phúc' }
  ],
  bank: [
    { id: 'BT-2041', time: '2026-10-28T09:41:00', bank: 'Vietcombank', amount: 250000, content: 'HD202600412 THANH TOAN', status: 'MATCHED', invoice: 'HD-2026-00412' },
    { id: 'BT-2040', time: '2026-10-28T09:20:00', bank: 'Vietcombank', amount: 80000, content: 'HD202600410 CK', status: 'AMOUNT_MISMATCH', invoice: 'HD-2026-00410', expected: 82000 },
    { id: 'BT-2039', time: '2026-10-28T08:57:00', bank: 'Vietcombank', amount: 3480000, content: 'QUAN COM BA TU CK TIEN HANG', status: 'UNMATCHED', invoice: null },
    { id: 'BT-2038', time: '2026-10-27T17:12:00', bank: 'Vietcombank', amount: 1500000, content: 'NGUYEN THI LAN CHUYEN TIEN', status: 'UNMATCHED', invoice: null },
    { id: 'BT-2037', time: '2026-10-27T15:03:00', bank: 'Vietcombank', amount: 245000, content: 'HD202600398', status: 'NEEDS_REFUND', invoice: 'HD-2026-00398' },
    { id: 'BT-2036', time: '2026-10-27T11:46:00', bank: 'Vietcombank', amount: 612000, content: 'HD202600391 THANH TOAN', status: 'MATCHED', invoice: 'HD-2026-00391' },
    { id: 'BT-2035', time: '2026-10-26T19:30:00', bank: 'Vietcombank', amount: 98000, content: 'HD202600377', status: 'REFUNDED', invoice: 'HD-2026-00377' }
  ],
  sessions: [
    { id: 's1', title: 'VAT sữa tươi có được giảm không?', when: 'Hôm nay, 09:42', ctx: 'Sữa tươi Vinamilk 1L' },
    { id: 's2', title: 'Ước tính thuế TNDN năm 2026', when: 'Hôm qua, 16:10', ctx: 'Hồ sơ doanh nghiệp' },
    { id: 's3', title: 'Hóa đơn trả hàng có phải xuất điều chỉnh?', when: '24/10/2026', ctx: 'Câu hỏi chung' },
    { id: 's4', title: 'Chi phí điện nước có được khấu trừ?', when: '21/10/2026', ctx: 'Câu hỏi chung' }
  ],
  citations: {
    vat: [
      { n: 1, document: 'Nghị định 174/2025/NĐ-CP về giảm thuế GTGT', location: 'Điều 1, khoản 1 — hàng hóa được giảm thuế', validity: 'Còn hiệu lực', quote: 'Giảm thuế giá trị gia tăng đối với các nhóm hàng hóa, dịch vụ đang áp dụng mức thuế suất 10%, trừ nhóm hàng hóa, dịch vụ quy định tại phụ lục kèm theo…', path: 'Thuế GTGT › Giảm thuế › 2025–2026', effective: '01/07/2025 – 31/12/2026' },
      { n: 2, document: 'Luật Thuế giá trị gia tăng số 48/2024/QH15', location: 'Điều 9 — Thuế suất', validity: 'Còn hiệu lực', quote: 'Mức thuế suất 10% áp dụng đối với hàng hóa, dịch vụ không thuộc trường hợp áp dụng mức thuế suất 0% và 5%…', path: 'Thuế GTGT › Thuế suất', effective: 'Từ 01/07/2025' }
    ],
    cit: [
      { n: 1, document: 'Luật Thuế thu nhập doanh nghiệp số 67/2025/QH15', location: 'Điều 10, khoản 2 — Thuế suất ưu đãi theo doanh thu', validity: 'Còn hiệu lực', quote: 'Thuế suất 15% áp dụng đối với doanh nghiệp có tổng doanh thu năm không quá 03 tỷ đồng…', path: 'Thuế TNDN › Thuế suất', effective: 'Từ kỳ tính thuế năm 2025' }
    ]
  }
};
