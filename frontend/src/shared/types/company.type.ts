// Khớp với CompanyResponse của backend (GET /api/company)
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
}

// Khớp với UpdateBankAccountRequest (PUT /api/company/{id}/bank-account)
interface UpdateBankAccountRequest {
  bankBin: string
  accountNo: string
  accountName: string
}

export type { Company, UpdateBankAccountRequest }
