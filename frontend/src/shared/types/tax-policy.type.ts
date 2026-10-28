// Khớp với TaxPolicyResponse trong 18-tax-policies.yaml
interface TaxBracket {
  id: number
  bracketOrder: number
  lowerBound: number
  upperBound: number | null
  rate: number
}

interface TaxPolicy {
  id: number
  name: string
  effectiveFrom: string
  effectiveTo: string | null
  description: string | null
  brackets: TaxBracket[]
}

interface TaxBracketRequest {
  lowerBound: number
  upperBound: number | null
  rate: number
}

interface CreateTaxPolicyRequest {
  name: string
  effectiveFrom: string
  effectiveTo?: string | null
  description?: string
  brackets: TaxBracketRequest[]
}

type UpdateTaxPolicyRequest = CreateTaxPolicyRequest

export type { TaxBracket, TaxPolicy, TaxBracketRequest, CreateTaxPolicyRequest, UpdateTaxPolicyRequest }
