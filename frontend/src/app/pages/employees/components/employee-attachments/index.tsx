import { Avatar, FileUpload, useToast } from '@/shared/design-system'
import type { Employee } from '@/shared/types/employee.type'
import { CONTRACT_ACCEPT, PHOTO_ACCEPT, getEmployeeFileError } from '../../employee.util'

interface EmployeeAttachmentsProps {
  /** Nhân viên đang sửa (null khi thêm mới) để hiện hợp đồng và ảnh hiện tại */
  employee: Employee | null
  contractFile: File | null
  photoFile: File | null
  disabled?: boolean
  onContractFileChange: (file: File | null) => void
  onPhotoFileChange: (file: File | null) => void
}

// Hợp đồng lao động và ảnh chân dung: kiểm tra cỡ và kiểu tệp bằng luật cũ (tối đa 5MB), báo lỗi bằng toast như trước
const EmployeeAttachments = ({
  employee,
  contractFile,
  photoFile,
  disabled,
  onContractFileChange,
  onPhotoFileChange
}: EmployeeAttachmentsProps) => {
  const toast = useToast()

  const pick = (files: File[], imagesOnly: boolean, onPick: (file: File | null) => void) => {
    const file = files[files.length - 1]
    if (!file) {
      onPick(null)
      return
    }
    const error = getEmployeeFileError(file, imagesOnly)
    if (error) toast.danger(error)
    else onPick(file)
  }

  return (
    <div className='rounded-card border-border-subtle bg-surface-subtle border p-4'>
      <div className='text-text-strong text-sm font-semibold'>Tài liệu đính kèm</div>
      <div className='mt-3 grid gap-4 md:grid-cols-2'>
        <div className='min-w-0'>
          <div className='mb-1 flex items-center justify-between gap-2'>
            <span className='text-text-secondary text-xs font-medium'>Hợp đồng lao động</span>
            {employee?.urlContract && !contractFile && (
              <a
                href={employee.urlContract}
                target='_blank'
                rel='noreferrer'
                download
                className='text-text-link text-sm hover:underline'
              >
                Xem / tải hiện tại
              </a>
            )}
          </div>
          <FileUpload
            accept={CONTRACT_ACCEPT}
            files={contractFile ? [contractFile] : []}
            onChange={(files) => pick(files, false, onContractFileChange)}
            disabled={disabled}
            hint={`${employee?.urlContract ? 'Thay hợp đồng' : 'Chọn hợp đồng'} · PDF/JPG/PNG/WEBP, tối đa 5MB.`}
          />
        </div>

        <div className='min-w-0'>
          <div className='mb-1 flex items-center justify-between gap-2'>
            <span className='text-text-secondary text-xs font-medium'>Ảnh chân dung</span>
            {employee?.photoUrl && !photoFile && <Avatar name={employee.fullName} src={employee.photoUrl} size={40} />}
          </div>
          <FileUpload
            accept={PHOTO_ACCEPT}
            files={photoFile ? [photoFile] : []}
            onChange={(files) => pick(files, true, onPhotoFileChange)}
            disabled={disabled}
            hint={`${employee?.photoUrl ? 'Thay ảnh' : 'Chọn ảnh'} · JPG/PNG/WEBP, tối đa 5MB.`}
          />
        </div>
      </div>
    </div>
  )
}

export default EmployeeAttachments
