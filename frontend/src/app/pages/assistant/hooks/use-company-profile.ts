import { useEffect, useState } from 'react'
import aiService from '@/shared/services/ai.service'
import type { CompanyProfile } from '@/shared/types/ai.type'

/**
 * Hồ sơ thuế của công ty (loại hình, phương pháp GTGT, ngành nghề) cho thanh ngữ cảnh của Trợ lý. Chủ doanh nghiệp khai
 * một lần ở trang Doanh nghiệp, mọi tài khoản dùng chung; AI cũng đọc đúng hồ sơ này từ ERP cho mọi câu hỏi
 * (spec 2026-11-17-company-profile-design). Lỗi thì coi như chưa khai: không chặn việc hỏi đáp.
 */
export function useCompanyProfile() {
  const [profile, setProfile] = useState<CompanyProfile | null>(null)
  useEffect(() => {
    let cancelled = false
    aiService
      .getCompany()
      .then(({ data }) => {
        if (!cancelled && data && typeof data === 'object' && 'configured' in data) setProfile(data)
      })
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [])
  return profile
}
