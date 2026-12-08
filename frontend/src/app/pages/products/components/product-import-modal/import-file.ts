// Loại file và cỡ file nhập sản phẩm (spec 2026-11-27-product-import §5–§9), dùng chung cho hộp thoại nhập ở trang Sản
// phẩm và nút đính kèm ở Trợ lý (Đợt 5). Java kiểm lại (ProductImportFileType); FE chỉ chặn sớm để không tải lên file
// chắc chắn bị từ chối. Excel/CSV/TXT do Java đọc (tối đa 1 MB); .md, .docx, PDF (cả bản scan) và ảnh .jpg/.png (cả
// .jfif của Chrome; Java chọn loại ảnh theo nội dung) do AI đọc (tối đa 10 MB)
export const IMPORT_ACCEPT = '.xlsx,.xls,.csv,.txt,.md,.docx,.pdf,.jpg,.jpeg,.jfif,.png'
/**
 * Ô chọn file: thêm .doc để chọn nhầm Word cũ thì importFileProblem báo cách lưu lại .docx. FileUpload chặn file ngoài
 * accept bằng câu chung "không đúng định dạng", không tới được câu hướng dẫn riêng.
 */
export const PICKER_ACCEPT = `${IMPORT_ACCEPT},.doc`
export const MAX_FILE_MB = 10
export const SHEET_MAX_MB = 1
export const SHEET_TOO_LARGE = `File Excel/CSV tối đa ${SHEET_MAX_MB} MB`

const MB = 1024 * 1024
const SHEET_EXTENSIONS = ['.xlsx', '.xls', '.csv', '.txt']

const extension = (name: string) => {
  const dot = name.lastIndexOf('.')
  return dot < 0 ? '' : name.slice(dot).toLowerCase()
}

export const isSheet = (file: File) => SHEET_EXTENSIONS.includes(extension(file.name))

/**
 * Câu báo nếu file không nhập được (sai loại, quá cỡ); null nếu gửi được. Hộp thoại nhập có FileUpload kiểm sẵn loại
 * file và 10 MB nên chỉ còn gặp phần 1 MB của Excel/CSV; nút đính kèm ở Trợ lý không có FileUpload nên cần cả hàm.
 */
export const importFileProblem = (file: File): string | null => {
  const ext = extension(file.name)
  if (ext === '.doc') {
    // cùng câu với Java
    return 'File Word cũ (.doc) chưa đọc được. Trong Word chọn Lưu thành → Word Document (.docx) rồi tải lên lại'
  }
  if (ext === '.heic' || ext === '.heif') {
    // cùng câu với Java: iPhone lưu ảnh dạng HEIC, Pillow phía AI chưa đọc được
    return 'Ảnh HEIC (iPhone) chưa đọc được. Trên điện thoại chọn chia sẻ ảnh dạng JPG, hoặc chụp màn hình ảnh đó rồi tải lên'
  }
  if (!IMPORT_ACCEPT.split(',').includes(ext)) {
    return 'Chưa nhận loại file này. Dùng Excel/CSV, .txt, .md, .docx, PDF hoặc ảnh .jpg/.png'
  }
  if (isSheet(file) && file.size > SHEET_MAX_MB * MB) return SHEET_TOO_LARGE
  if (file.size > MAX_FILE_MB * MB) return `File tối đa ${MAX_FILE_MB} MB`
  return null
}
