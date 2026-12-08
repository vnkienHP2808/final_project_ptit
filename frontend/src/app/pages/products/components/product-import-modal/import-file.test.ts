// Đợt 5: kiểm file nhập dùng chung cho hộp thoại nhập và nút đính kèm ở Trợ lý; câu báo như Java (ProductImportFileType)
import { importFileProblem } from './import-file'

const sized = (name: string, bytes: number) => new File([new Uint8Array(bytes)], name)

it('chặn sớm file sai loại hoặc quá cỡ, câu báo như Java; đuôi viết hoa vẫn nhận', () => {
  expect(importFileProblem(sized('cu.doc', 10))).toMatch(/^File Word cũ \(\.doc\) chưa đọc được/)
  expect(importFileProblem(sized('bang.numbers', 10))).toMatch(/^Chưa nhận loại file này/)
  expect(importFileProblem(sized('khong-duoi', 10))).toMatch(/^Chưa nhận loại file này/)
  expect(importFileProblem(sized('lon.CSV', 1024 * 1024 + 1))).toBe('File Excel/CSV tối đa 1 MB')
  expect(importFileProblem(sized('scan.pdf', 10 * 1024 * 1024 + 1))).toBe('File tối đa 10 MB')
  expect(importFileProblem(sized('ANH.JPG', 3 * 1024 * 1024))).toBeNull()
  expect(importFileProblem(sized('anh-tu-chrome.jfif', 2 * 1024 * 1024))).toBeNull()
  expect(importFileProblem(sized('bang.xlsx', 1024 * 1024))).toBeNull()
  expect(importFileProblem(sized('mo-ta.docx', 5 * 1024 * 1024))).toBeNull()
})

it('ảnh HEIC của iPhone nhận câu gợi ý chia sẻ dạng JPG như Java, không phải câu chung', () => {
  for (const name of ['IMG_0001.HEIC', 'anh.heif']) {
    expect(importFileProblem(sized(name, 10))).toBe(
      'Ảnh HEIC (iPhone) chưa đọc được. Trên điện thoại chọn chia sẻ ảnh dạng JPG, hoặc chụp màn hình ảnh đó rồi tải lên'
    )
  }
})
