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

export type { Company, UpdateBankAccountRequest, UpdateCompanyRequest }
