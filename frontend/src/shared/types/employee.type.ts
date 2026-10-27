export type Gender = 'MALE' | 'FEMALE' | 'OTHER'
export type ContractType = 'PROBATION' | 'FIXED_TERM' | 'INDEFINITE'

export interface Employee {
  id: number
  code: string
  fullName: string
  dob: string | null
  gender: Gender | null
  idNumber: string | null
  address: string | null
  phone: string | null
  email: string | null
  department: string | null
  position: string | null
  contractType: ContractType
  startDate: string
  endDate: string | null
  baseSalary: number
  insuranceNo: string | null
  insuranceJoinDate: string | null
  personalTaxCode: string | null
  bankAccount: string | null
  dependentsCount: number | null
  insuranceSalary: number | null
  urlContract: string | null
  photoUrl: string | null
  userId: number | null
  accountUsername: string | null
}

export interface EmployeeListParams {
  page: number
  size: number
  search?: string
  department?: string
  contractType?: ContractType
}

export interface CreateEmployeeRequest {
  fullName: string
  dob?: string | null
  gender?: Gender
  idNumber?: string | null
  address?: string
  phone?: string
  email?: string
  department?: string
  position?: string
  startDate: string
  contractType: ContractType
  baseSalary: number
  insuranceNo?: string
  insuranceJoinDate?: string | null
  personalTaxCode?: string | null
  bankAccount?: string
  dependentsCount?: number
  insuranceSalary?: number | null
  createAccount?: boolean
  roleCodes?: string[]
}

export interface UpdateEmployeeRequest {
  fullName?: string
  dob?: string | null
  gender?: Gender
  idNumber?: string | null
  address?: string
  phone?: string
  email?: string
  department?: string
  position?: string
  startDate?: string
  endDate?: string | null
  contractType?: ContractType
  baseSalary?: number
  insuranceNo?: string
  insuranceJoinDate?: string | null
  personalTaxCode?: string | null
  bankAccount?: string
  dependentsCount?: number
  insuranceSalary?: number | null
}

export type { Employee as EmployeeResponse }
