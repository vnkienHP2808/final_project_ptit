import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import { Button, Field, Input, NumberInput } from '@/shared/design-system'
import { RATE_PRESETS } from '../../tax-category-form.util'
import type { TaxCategoryFormValues, TaxCategoryInputErrorProps } from '../../tax-category-form.type'

interface TaxCategoryBasicFieldsProps extends TaxCategoryInputErrorProps {
  control: Control<TaxCategoryFormValues>
  errors: FieldErrors<TaxCategoryFormValues>
  isEditing: boolean
  onApplyPreset: (rate: number) => void
}

const TaxCategoryBasicFields = ({
  control,
  errors,
  isEditing,
  onApplyPreset,
  getInputError,
  onInputInvalid
}: TaxCategoryBasicFieldsProps) => (
  <>
    <Field
      label='Tên mức thuế'
      htmlFor='tax-category-name'
      required
      error={errors.name?.message}
      hint='Ví dụ: VAT 8% – áp dụng từ 01/07/2026'
    >
      <Controller
        control={control}
        name='name'
        rules={{
          required: 'Vui lòng nhập tên mức thuế',
          maxLength: { value: 100, message: 'Tên mức thuế tối đa 100 ký tự' },
          validate: (value) => value.trim().length > 0 || 'Vui lòng nhập tên mức thuế'
        }}
        render={({ field }) => (
          <Input
            {...field}
            id='tax-category-name'
            icon='tag'
            placeholder='Ví dụ: VAT 8%'
            maxLength={100}
            autoComplete='off'
            data-autofocus
            error={Boolean(errors.name)}
          />
        )}
      />
    </Field>

    <Field
      label='Thuế suất'
      htmlFor='tax-category-rate'
      required
      error={errors.rate?.message}
      hint='Nhập từ 0 đến 100%.'
    >
      <Controller
        control={control}
        name='rate'
        rules={{
          // Cùng thứ tự với luật cũ: chữ gõ sai, bắt buộc, nhỏ nhất, lớn nhất
          validate: (value) => {
            const inputError = getInputError('rate')
            if (inputError) return inputError
            if (value === null || value === undefined) return 'Vui lòng nhập thuế suất'
            if (value < 0) return 'Thuế suất không được nhỏ hơn 0%'
            if (value > 100) return 'Thuế suất không được lớn hơn 100%'
            return true
          }
        }}
        render={({ field }) => (
          // Không đặt min/max cho ô: số ngoài khoảng vẫn vào form để luật ở trên báo đúng câu cũ
          <NumberInput
            id='tax-category-rate'
            ref={field.ref}
            name={field.name}
            value={field.value}
            onChange={field.onChange}
            onBlur={field.onBlur}
            onInvalidChange={(message) => onInputInvalid('rate', message)}
            decimals={2}
            suffix='%'
            placeholder='Ví dụ: 8'
            error={Boolean(errors.rate)}
          />
        )}
      />
      {!isEditing && (
        <div className='mt-1 flex flex-wrap items-center gap-1.5'>
          <span className='text-text-muted text-xs'>Chọn nhanh:</span>
          {RATE_PRESETS.map((rate) => (
            <Button key={rate} size='sm' variant='subtle' onClick={() => onApplyPreset(rate)}>
              {rate}%
            </Button>
          ))}
        </div>
      )}
    </Field>
  </>
)

export default TaxCategoryBasicFields
