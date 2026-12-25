import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import type { Dayjs } from 'dayjs'
import { DatePicker, Field, Textarea } from '@/shared/design-system'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import type { TaxCategoryFormValues, TaxCategoryInputErrorProps } from '../../tax-category-form.type'

interface TaxCategoryValidityFieldsProps extends TaxCategoryInputErrorProps {
  control: Control<TaxCategoryFormValues>
  errors: FieldErrors<TaxCategoryFormValues>
  isEditing: boolean
  category: TaxCategory | null
  effectiveFrom: Dayjs | null
  /** Số ký tự mô tả đang có, thay cho bộ đếm showCount của Ant Design */
  descriptionLength: number
}

const END_BEFORE_START_MESSAGE = 'Ngày kết thúc phải sau hoặc bằng ngày bắt đầu'
const LOCKED_END_MESSAGE = 'Có thể đổi ngày, không thể xóa giới hạn đã có.'
// Câu của DatePicker khi ngày nằm ngoài minDate; ở ô kết thúc minDate chính là ngày bắt đầu nên đổi về câu cũ

const TaxCategoryValidityFields = ({
  control,
  errors,
  isEditing,
  category,
  descriptionLength,
  getInputError,
  onInputInvalid
}: TaxCategoryValidityFieldsProps) => {
  // Bản cũ tắt nút xóa ngày kết thúc khi sửa mức thuế đã có giới hạn; ô mới xóa được bằng bàn phím nên chặn ở luật
  const isEndLocked = isEditing && Boolean(category?.effectiveTo)

  return (
    <>
      <div className='grid grid-cols-1 gap-4 sm:grid-cols-2'>
        <Field
          label='Bắt đầu hiệu lực'
          htmlFor='tax-category-effective-from'
          required
          error={errors.effectiveFrom?.message}
        >
          <Controller
            control={control}
            name='effectiveFrom'
            rules={{
              validate: (value) =>
                getInputError('effectiveFrom') ?? (value ? true : 'Vui lòng chọn ngày bắt đầu hiệu lực')
            }}
            render={({ field }) => (
              <DatePicker
                id='tax-category-effective-from'
                value={field.value}
                onChange={field.onChange}
                onInvalidChange={(message) => onInputInvalid('effectiveFrom', message)}
                placeholder='Chọn ngày'
                error={Boolean(errors.effectiveFrom)}
              />
            )}
          />
        </Field>

        <Field
          label='Kết thúc hiệu lực'
          htmlFor='tax-category-effective-to'
          error={errors.effectiveTo?.message}
          hint={isEndLocked ? LOCKED_END_MESSAGE : 'Để trống nếu mức thuế không có ngày kết thúc.'}
        >
          <Controller
            control={control}
            name='effectiveTo'
            rules={{
              validate: (value, values) => {
                const inputError = getInputError('effectiveTo')
                if (inputError) return inputError
                if (!value) return isEndLocked ? LOCKED_END_MESSAGE : true
                if (!values.effectiveFrom) return true
                return !value.startOf('day').isBefore(values.effectiveFrom.startOf('day')) || END_BEFORE_START_MESSAGE
              }
            }}
            render={({ field }) => (
              <DatePicker
                id='tax-category-effective-to'
                value={field.value}
                onChange={field.onChange}
                onInvalidChange={(message) => onInputInvalid('effectiveTo', message)}
                // Không đặt minDate: ngày kết thúc trước ngày bắt đầu vẫn được nhận và để luật validate báo lỗi,
                // nhờ vậy lùi ngày bắt đầu là hết lỗi mà không phải gõ lại ngày kết thúc
                placeholder='Không giới hạn'
                error={Boolean(errors.effectiveTo)}
              />
            )}
          />
        </Field>
      </div>

      <Field
        label='Mô tả'
        htmlFor='tax-category-description'
        error={errors.description?.message}
        hint={
          <span className='flex justify-between gap-2'>
            <span>Tối đa 500 ký tự.</span>
            <span className='sb-num'>{descriptionLength}/500</span>
          </span>
        }
      >
        <Controller
          control={control}
          name='description'
          rules={{ maxLength: { value: 500, message: 'Mô tả tối đa 500 ký tự' } }}
          render={({ field }) => (
            <Textarea
              {...field}
              id='tax-category-description'
              rows={3}
              maxLength={500}
              placeholder='Ghi chú thêm về mức thuế này (không bắt buộc)'
              error={Boolean(errors.description)}
            />
          )}
        />
      </Field>
    </>
  )
}

export default TaxCategoryValidityFields
