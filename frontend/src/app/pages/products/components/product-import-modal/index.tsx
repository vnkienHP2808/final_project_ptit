import { useEffect, useRef, useState } from 'react'
import { Alert, Button, DataTable, Dialog, FileUpload, Money, type DataColumn } from '@/shared/design-system'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import productService from '@/shared/services/product.service'
import type {
  ProductDraft,
  ProductImportColumns,
  ProductImportErrorRow,
  ProductImportPreview,
  ProductImportResult,
  VariantDraft
} from '@/shared/types/product.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import ColumnMapping from './column-mapping'
import DraftEditor from './draft-editor'
import { toEditable, type EditableDraft } from './draft-editor.util'
import { MAX_FILE_MB, PICKER_ACCEPT, importFileProblem } from './import-file'

/**
 * Mở hộp thoại với file đã đọc sẵn (thẻ "Đã đọc N sản phẩm" ở Trợ lý, Đợt 5). preview null: chỉ chọn sẵn file, bấm Xem
 * trước để đọc lại. Nơi dùng giữ seed trong state: đổi seed khi đang mở là bắt đầu lại từ seed mới.
 */
export interface ProductImportSeed {
  file: File
  preview: ProductImportPreview | null
}

// Kết quả xem trước -> trạng thái hộp thoại. Còn trường bắt buộc chưa có cột thì chưa có bản xem trước: người dùng chọn
// cột rồi xem trước lại
const fromPreview = (data: ProductImportPreview | null) => {
  const columnsView = data?.columns ?? null
  const ready = data && !(columnsView && columnsView.missing.length > 0) ? data : null
  return {
    columnsView,
    chosen: columnsView?.columns ?? {},
    preview: ready,
    items: ready?.extracted ? toEditable(ready) : []
  }
}

interface ProductImportModalProps {
  open: boolean
  onClose: () => void
  /** Sau khi bấm Xác nhận: confirmed = Java đã trả kết quả; false = lỗi (hết giờ thì máy chủ có thể vẫn đã tạo) */
  onImported: (confirmed: boolean) => void
  seed?: ProductImportSeed | null
}

const AUTO_CODE = 'Tự sinh'

// mỗi dòng bảng xem trước là một biến thể, kèm thông tin chung của sản phẩm
interface PreviewRow {
  key: string
  product: ProductDraft
  variant: VariantDraft
}

const toPreviewRows = (products: ProductDraft[]): PreviewRow[] =>
  products.flatMap((product, p) => product.variants.map((variant, v) => ({ key: `${p}-${v}`, product, variant })))

const codeCell = (code: string | null) =>
  code ? <span className='sb-mono'>{code}</span> : <span className='text-text-muted'>{AUTO_CODE}</span>

const previewColumns: DataColumn<PreviewRow>[] = [
  { key: 'rowNumber', title: 'Dòng', width: 56, align: 'num', render: (row) => row.variant.rowNumber ?? '-' },
  { key: 'name', title: 'Sản phẩm', render: (row) => row.product.name },
  { key: 'variantName', title: 'Biến thể', render: (row) => row.variant.variantName },
  { key: 'unit', title: 'ĐVT', width: 70, render: (row) => row.product.unit },
  { key: 'categoryName', title: 'Nhóm', render: (row) => row.product.categoryName ?? '-' },
  { key: 'taxName', title: 'Thuế', width: 80, render: (row) => row.product.taxName },
  { key: 'sku', title: 'SKU', width: 110, render: (row) => codeCell(row.variant.sku) },
  { key: 'barcode', title: 'Mã vạch', width: 130, render: (row) => codeCell(row.variant.barcode) },
  {
    key: 'costPrice',
    title: 'Giá nhập',
    width: 100,
    align: 'num',
    render: (row) => <Money value={row.variant.costPrice} />
  },
  {
    key: 'salePrice',
    title: 'Giá bán',
    width: 100,
    align: 'num',
    render: (row) => <Money value={row.variant.salePrice} />
  }
]

const errorColumns: DataColumn<ProductImportErrorRow>[] = [
  {
    key: 'rowNumbers',
    title: 'Dòng',
    width: 80,
    render: (row) => (row.rowNumbers.length > 0 ? row.rowNumbers.join(', ') : '-')
  },
  { key: 'productName', title: 'Sản phẩm', width: 180, render: (row) => row.productName ?? '-' },
  { key: 'message', title: 'Lỗi' }
]

const errorKey = (row: ProductImportErrorRow) => `${row.rowNumbers.join(',')}|${row.productName ?? ''}|${row.message}`

const ProductImportModal = ({ open, onClose, onImported, seed }: ProductImportModalProps) => {
  const { showSuccess, showError } = useNotificationHook()
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<ProductImportPreview | null>(null)
  const [result, setResult] = useState<ProductImportResult | null>(null)
  const [downloading, setDownloading] = useState(false)
  const [previewing, setPreviewing] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [confirmError, setConfirmError] = useState<string | null>(null)
  // bảng ghép cột của lần xem trước gần nhất (Đợt 2) và cột người dùng đang chọn; giữ lại khi xem trước lại bị lỗi
  const [columnsView, setColumnsView] = useState<ProductImportColumns | null>(null)
  const [chosen, setChosen] = useState<Record<string, number>>({})
  // lần xem trước mới nhất: đóng/mở lại hộp thoại hoặc đổi file thì tăng lên, kết quả về muộn của lần cũ bị bỏ
  const previewRequest = useRef(0)
  // Đợt 3: bảng sửa của file AI đọc; edited = đã sửa sau lần kiểm tra gần nhất, phải Kiểm tra lại mới xác nhận được
  const [items, setItems] = useState<EditableDraft[]>([])
  const [edited, setEdited] = useState(false)
  const [checking, setChecking] = useState(false)
  // Kiểm tra lại gộp bản nháp cùng tên, cùng ĐVT, nhóm hàng, thuế (Java, sửa nhóm B): nhớ bảng trước lần kiểm để hoàn
  // tác khi gộp nhầm. Chỉ hiện khi bảng còn đúng là kết quả của lần kiểm đó (after); sửa, đổi file, xem trước lại thì thôi
  const [merge, setMerge] = useState<{ before: EditableDraft[]; after: EditableDraft[] } | null>(null)
  // Java có bật đọc file bằng AI không; chưa biết (đang hỏi, hỏi lỗi) thì mô tả như khi bật, Java vẫn báo đúng câu khi
  // xem trước file cần AI
  const [aiEnabled, setAiEnabled] = useState(true)

  useEffect(() => {
    if (!open) return
    let current = true
    const load = async () => {
      try {
        const response = await productService.getImportOptions()
        if (current) setAiEnabled(response.data.data.aiEnabled)
      } catch {
        // giữ mô tả mặc định
      }
    }
    void load()
    return () => {
      current = false
    }
  }, [open])

  useEffect(() => {
    if (open) {
      previewRequest.current += 1
      const shown = fromPreview(seed?.preview ?? null)
      setPreviewing(false)
      setChecking(false)
      setEdited(false)
      setFile(seed?.file ?? null)
      setPreview(shown.preview)
      setItems(shown.items)
      setResult(null)
      setConfirmError(null)
      setColumnsView(shown.columnsView)
      setChosen(shown.chosen)
    }
  }, [open, seed])

  const handleFilesChange = (files: File[]) => {
    // chưa gửi lên ngay, chờ bấm "Xem trước"
    const picked = files[0] ?? null
    const problem = picked ? importFileProblem(picked) : null
    if (problem) {
      showError(problem)
      return
    }
    previewRequest.current += 1
    setPreviewing(false)
    setChecking(false)
    setItems([])
    setEdited(false)
    setFile(picked)
    setPreview(null)
    setResult(null)
    setConfirmError(null)
    setColumnsView(null)
    setChosen({})
  }

  // đổi cột thì bản xem trước cũ không còn đúng: bỏ để không xác nhận nhầm, bấm Xem trước để đọc lại
  const handleColumnChange = (field: string, column: number | null) => {
    setChosen((current) => {
      const next = { ...current }
      if (column === null) delete next[field]
      else next[field] = column
      return next
    })
    setPreview(null)
    setResult(null)
  }

  const handleDownloadTemplate = async () => {
    setDownloading(true)
    try {
      const response = await productService.downloadImportTemplate()
      const url = URL.createObjectURL(response.data)
      const link = document.createElement('a')
      link.href = url
      link.download = 'mau-nhap-san-pham.xlsx'
      link.click()
      URL.revokeObjectURL(url)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setDownloading(false)
    }
  }

  const handlePreview = async () => {
    if (!file) return
    const request = ++previewRequest.current
    setPreviewing(true)
    setResult(null)
    setConfirmError(null)
    try {
      const choice = columnsView ? { headerIndex: columnsView.headerIndex, columns: chosen } : undefined
      const response = await productService.previewImport(file, choice)
      if (request !== previewRequest.current) return
      const data = response.data.data
      const shown = fromPreview(data)
      setColumnsView(shown.columnsView)
      setChosen(shown.chosen)
      if (!shown.preview) {
        // còn trường bắt buộc chưa có cột: chưa có bản xem trước, người dùng chọn cột rồi xem trước lại
        setPreview(null)
        return
      }
      setPreview(shown.preview)
      setItems(shown.items)
      setEdited(false)
      if (data.errorCount > 0) {
        showError(`Có ${data.errorCount} sản phẩm lỗi, xem chi tiết bên dưới`)
      } else {
        showSuccess('File hợp lệ, có thể xác nhận nhập')
      }
    } catch (error) {
      if (request !== previewRequest.current) return
      setPreview(null)
      showError(getErrorMessage(error))
    } finally {
      if (request === previewRequest.current) setPreviewing(false)
    }
  }

  // sửa bảng thì bản đã kiểm không còn đúng: khóa Xác nhận tới khi Kiểm tra lại
  const handleEdit = (next: EditableDraft[]) => {
    setItems(next)
    setEdited(true)
    setResult(null)
  }

  const handleUndoMerge = () => {
    if (!merge) return
    handleEdit(merge.before)
    setMerge(null)
  }

  const handleCheck = async () => {
    const request = ++previewRequest.current
    setChecking(true)
    try {
      const response = await productService.checkImport(items.map((item) => item.draft))
      if (request !== previewRequest.current) return
      const checked = response.data.data
      // Java chỉ kiểm các bản nháp gửi lên; lỗi gộp không có bản nháp (cùng tên khác thuế, thiếu tên) của lần xem trước
      // vẫn còn, giữ lại để người dùng thấy sản phẩm đó không được nhập
      const kept = preview?.errorRows.filter((row) => !row.draft) ?? []
      const data = {
        ...checked,
        errorRows: [...checked.errorRows, ...kept],
        errorCount: checked.errorCount + kept.length
      }
      const next = toEditable(data)
      setPreview(data)
      setItems(next)
      setMerge(next.length < items.length ? { before: items, after: next } : null)
      setEdited(false)
      if (data.errorCount > 0) {
        showError(`Còn ${data.errorCount} sản phẩm lỗi, xem chi tiết bên dưới`)
      } else {
        showSuccess('Đã kiểm tra, có thể xác nhận nhập')
      }
    } catch (error) {
      if (request !== previewRequest.current) return
      showError(getErrorMessage(error))
    } finally {
      if (request === previewRequest.current) setChecking(false)
    }
  }

  const handleConfirm = async () => {
    if (!preview || preview.products.length === 0) return
    setConfirming(true)
    try {
      const response = await productService.confirmImport(preview.products)
      setResult(response.data.data)
      // bỏ bản xem trước để không bấm xác nhận lần hai
      setPreview(null)
      // không tạo được sản phẩm nào (vd đều trùng tên) thì không báo thành công
      if (response.data.data.createdCount > 0) {
        showSuccess(response.data.message)
      } else {
        showError(response.data.message)
      }
      onImported(true)
    } catch (error) {
      // Hết giờ chờ thì máy chủ có thể vẫn tạo xong: bỏ bản xem trước để không bấm lại trên bản cũ, tải lại danh sách,
      // bắt xem trước lại (sản phẩm đã tạo sẽ báo trùng tên)
      const message = getErrorMessage(error)
      setPreview(null)
      setConfirmError(
        `${message} Bấm Xem trước để kiểm tra lại: sản phẩm đã tạo (nếu có) sẽ báo "Đã có sản phẩm cùng tên".`
      )
      showError(message)
      onImported(false)
    } finally {
      setConfirming(false)
    }
  }

  return (
    <Dialog
      open={open}
      title='Nhập sản phẩm từ file'
      // bảng sửa có 9 cột nhập liệu: hộp thoại rộng hơn để tên, thuế, giá không bị cắt
      size={preview?.extracted && items.length > 0 ? 'xl' : 'lg'}
      // đang xác nhận thì không đóng được (Esc, nút X): kết quả chưa về
      onClose={confirming ? undefined : onClose}
      footer={
        <>
          <Button onClick={onClose} disabled={confirming}>
            Đóng
          </Button>
          <Button onClick={handlePreview} loading={previewing} disabled={!file || confirming || checking}>
            Xem trước
          </Button>
          {preview?.extracted && (
            // còn lỗi thì kiểm lại được không cần sửa (vd vừa tạo nhóm hàng trong ERP)
            <Button
              onClick={handleCheck}
              loading={checking}
              disabled={(!edited && preview.errorCount === 0) || confirming || previewing}
            >
              Kiểm tra lại
            </Button>
          )}
          <Button
            variant='primary'
            onClick={handleConfirm}
            loading={confirming}
            disabled={!preview || preview.products.length === 0 || previewing || edited || checking}
          >
            Xác nhận nhập
          </Button>
        </>
      }
    >
      <div className='mb-3 flex items-center justify-between gap-3'>
        {aiEnabled ? (
          <span className='text-text-muted text-sm'>
            Dùng file mẫu hoặc file Excel sẵn có: hệ thống nhận các tên cột thường gặp như Tên hàng, ĐVT, Giá vốn, Giá
            bán; tên cột khác thì AI ghép cột. File .md, .docx, PDF (cả bản scan) và ảnh chụp bảng giá do AI đọc, bạn
            sửa lại trong bảng trước khi xác nhận.
          </span>
        ) : (
          <span className='text-text-muted text-sm'>
            Dùng file mẫu hoặc file Excel/CSV sẵn có: hệ thống nhận các tên cột thường gặp như Tên hàng, ĐVT, Giá vốn,
            Giá bán. Đọc file bằng AI đang tắt nên tên cột phải giống file mẫu; chưa đọc được .md, .docx, PDF và ảnh.
          </span>
        )}
        <Button icon='download' onClick={handleDownloadTemplate} loading={downloading}>
          Tải file mẫu
        </Button>
      </div>

      <FileUpload
        accept={PICKER_ACCEPT}
        maxSizeMb={MAX_FILE_MB}
        files={file ? [file] : []}
        onChange={handleFilesChange}
        // đang xem trước/xác nhận thì không đổi file, tránh lấy về bản xem trước cũ
        disabled={confirming || previewing || checking}
        hint={
          aiEnabled
            ? 'Excel/CSV tối đa 1 MB; .md, .docx, PDF, ảnh .jpg/.png tối đa 10 MB'
            : 'Excel/CSV, .txt dạng bảng tối đa 1 MB'
        }
      />

      {columnsView && (
        <ColumnMapping
          view={columnsView}
          chosen={chosen}
          disabled={previewing || confirming}
          onChange={handleColumnChange}
        />
      )}

      {confirmError && (
        <div className='mt-4'>
          <Alert tone='danger' title={confirmError} />
        </div>
      )}

      {preview && preview.extracted && (
        <div className='mt-4 flex flex-col gap-2'>
          <Alert
            tone={preview.errorCount > 0 ? 'warning' : 'success'}
            title={`Hợp lệ ${preview.productCount} sản phẩm (${preview.variantCount} biến thể), lỗi ${preview.errorCount} sản phẩm`}
          />
          <Alert
            tone={edited ? 'warning' : 'info'}
            title={
              edited
                ? 'Đã sửa bảng. Bấm Kiểm tra lại trước khi xác nhận'
                : 'AI đọc file nên có thể sai: kiểm tra tên, ĐVT, thuế, giá trước khi xác nhận'
            }
          />
          {merge && merge.after === items && (
            <Alert
              tone='info'
              title='Đã gộp các dòng cùng tên, cùng ĐVT, nhóm hàng, thuế thành biến thể của một sản phẩm'
              actions={
                <Button size='sm' onClick={handleUndoMerge} disabled={checking || confirming}>
                  Hoàn tác gộp
                </Button>
              }
            >
              Gộp nhầm thì bấm Hoàn tác gộp rồi đổi tên một dòng cho khác.
            </Alert>
          )}
          {items.length > 0 && <DraftEditor items={items} disabled={checking || confirming} onChange={handleEdit} />}
          {preview.errorRows.some((row) => !row.draft) && (
            <DataTable<ProductImportErrorRow>
              compact
              maxHeight={160}
              rowKey={errorKey}
              columns={errorColumns}
              rows={preview.errorRows.filter((row) => !row.draft)}
            />
          )}
        </div>
      )}

      {preview && !preview.extracted && (
        <div className='mt-4 flex flex-col gap-2'>
          <Alert
            tone={preview.errorCount > 0 ? 'warning' : 'success'}
            title={`Hợp lệ ${preview.productCount} sản phẩm (${preview.variantCount} biến thể), lỗi ${preview.errorCount} sản phẩm`}
          />
          {preview.products.length > 0 && (
            <DataTable<PreviewRow>
              compact
              maxHeight={240}
              rowKey={(row) => row.key}
              columns={previewColumns}
              rows={toPreviewRows(preview.products)}
            />
          )}
          {preview.errorRows.length > 0 && (
            <DataTable<ProductImportErrorRow>
              compact
              maxHeight={160}
              rowKey={errorKey}
              columns={errorColumns}
              rows={preview.errorRows}
            />
          )}
        </div>
      )}

      {result && (
        <div className='mt-4 flex flex-col gap-2'>
          <Alert
            tone={result.errors.length > 0 ? 'warning' : 'success'}
            title={`Đã tạo ${result.createdCount} sản phẩm, bỏ qua ${result.skippedCount} sản phẩm`}
          />
          {result.errors.length > 0 && (
            <DataTable<ProductImportErrorRow>
              compact
              maxHeight={160}
              rowKey={errorKey}
              columns={errorColumns}
              rows={result.errors}
            />
          )}
        </div>
      )}
    </Dialog>
  )
}

export default ProductImportModal
