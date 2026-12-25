import { act, renderHook, waitFor } from '@testing-library/react'
import { vi } from 'vitest'
import aiService from '@/shared/services/ai.service'
import { ERP_ACTION_EVENT } from '../components/action-cards/erp-action-event'
import { useCompanyProfile } from './use-company-profile'

vi.mock('@/shared/services/ai.service', () => ({ default: { getCompany: vi.fn() } }))
const svc = vi.mocked(aiService)

const fire = (kind: string) =>
  act(() => {
    window.dispatchEvent(new CustomEvent(ERP_ACTION_EVENT, { detail: { kind, id: 'x' } }))
  })

beforeEach(() => {
  vi.clearAllMocks()
  svc.getCompany.mockResolvedValue({ data: { configured: true, vat_method: 'DIRECT' } } as never)
})

it('loads the profile again when a profile card was applied, and ignores other kinds', async () => {
  const { result } = renderHook(() => useCompanyProfile())
  await waitFor(() => expect(result.current).not.toBeNull())
  expect(svc.getCompany).toHaveBeenCalledTimes(1)

  fire('set_product_tax_category')
  expect(svc.getCompany).toHaveBeenCalledTimes(1)

  svc.getCompany.mockResolvedValue({ data: { configured: true, vat_method: 'DEDUCTION' } } as never)
  fire('update_company_tax_profile')
  await waitFor(() => expect(svc.getCompany).toHaveBeenCalledTimes(2))
  await waitFor(() => expect(result.current).toMatchObject({ vat_method: 'DEDUCTION' }))
})

it('stops listening on unmount', async () => {
  const { unmount } = renderHook(() => useCompanyProfile())
  await waitFor(() => expect(svc.getCompany).toHaveBeenCalledTimes(1))
  unmount()
  fire('update_company_tax_profile')
  expect(svc.getCompany).toHaveBeenCalledTimes(1)
})
