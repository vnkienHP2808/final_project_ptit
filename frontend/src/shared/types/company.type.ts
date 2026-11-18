interface Company {
  id: number
  name: string
  taxCode: string
  address: string | null
  phone: string | null
  email: string | null
  bankBin: string | null
  bankAccountNo: string | null
  bankAccountName: string | null
  bankConfigured: boolean
  /** Hồ sơ thuế dùng chung cho Trợ lý AI: UNKNOWN | COMPANY | SOLE_PROPRIETOR | HOUSEHOLD */
  businessType?: BusinessType
  /** UNKNOWN | DEDUCTION | DIRECT */
  vatMethod?: VatMethod
  mainIndustry?: string | null
}

type BusinessType = 'UNKNOWN' | 'COMPANY' | 'SOLE_PROPRIETOR' | 'HOUSEHOLD'
type VatMethod = 'UNKNOWN' | 'DEDUCTION' | 'DIRECT'

interface UpdateBankAccountRequest {
  bankBin: string
  accountNo: string
  accountName: string
}

interface UpdateCompanyRequest {
  name: string
  taxCode: string
  address: string | null
  phone: string | null
  email: string | null
}

/** PUT /company/{id}/tax-profile: hồ sơ thuế dùng chung cho Trợ lý AI */
interface UpdateTaxProfileRequest {
  businessType: BusinessType
  vatMethod: VatMethod
  /** Chuỗi rỗng thì xóa ngành nghề */
  mainIndustry: string
}

export type {
  BusinessType,
  Company,
  UpdateBankAccountRequest,
  UpdateCompanyRequest,
  UpdateTaxProfileRequest,
  VatMethod
}
