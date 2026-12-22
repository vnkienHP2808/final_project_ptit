package com.smallbizmanager.backend.service;

import java.text.Normalizer;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.UpdateBankAccountRequest;
import com.smallbizmanager.backend.dto.request.UpdateCompanyRequest;
import com.smallbizmanager.backend.dto.request.UpdateTaxProfileRequest;
import com.smallbizmanager.backend.dto.response.CompanyResponse;
import com.smallbizmanager.backend.entity.CompanyInfo;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class CompanyService {

    CompanyInfoRepository companyInfoRepository;

    @Transactional(readOnly = true)
    public CompanyResponse getCompany() {
        CompanyInfo company = companyInfoRepository.findById(1L)
                .orElseThrow(() -> new AppException("COMPANY_NOT_CONFIGURED", "Chưa có hồ sơ công ty", HttpStatus.NOT_FOUND));
        return toResponse(company);
    }

    @Transactional
    public CompanyResponse updateCompanyInfo(Long id, UpdateCompanyRequest request) {

        CompanyInfo company = companyInfoRepository.findById(id)
                .orElseThrow(() -> new AppException("COMPANY_NOT_CONFIGURED", "Chưa có hồ sơ công ty", HttpStatus.NOT_FOUND));

        company.setName(normalizeName(request.name()));
        company.setTaxCode(request.taxCode().trim());
        company.setAddress(trimToNull(request.address()));
        company.setPhone(trimToNull(request.phone()));
        company.setEmail(trimToNull(request.email()));

        return toResponse(companyInfoRepository.save(company));
    }

    // Hồ sơ thuế dùng chung cho Trợ lý AI (loại hình, phương pháp GTGT, ngành nghề chính).
    // Đổi phương pháp GTGT thì doanh thu dashboard đổi cách tính (gồm/không gồm VAT) nên xóa cache dashboard.
    @CacheEvict(cacheNames = "dashboard", allEntries = true)
    @Transactional
    public CompanyResponse updateTaxProfile(Long id, UpdateTaxProfileRequest request) {

        CompanyInfo company = companyInfoRepository.findById(id)
                .orElseThrow(() -> new AppException("COMPANY_NOT_CONFIGURED", "Chưa có hồ sơ công ty", HttpStatus.NOT_FOUND));

        company.setBusinessType(request.businessType());
        company.setVatMethod(request.vatMethod());
        company.setMainIndustry(trimToNull(request.mainIndustry()));

        return toResponse(companyInfoRepository.save(company));
    }

    @Transactional
    public CompanyResponse updateBankAccount(Long id, UpdateBankAccountRequest request) {

        CompanyInfo company = companyInfoRepository.findById(id)
                .orElseThrow(() -> new AppException("COMPANY_NOT_CONFIGURED", "Chưa có hồ sơ công ty", HttpStatus.NOT_FOUND));

        company.setBankBin(request.bankBin().trim());
        company.setBankAccountNo(request.accountNo().trim());
        company.setBankAccountName(normalizeAccountName(request.accountName()));

        return toResponse(companyInfoRepository.save(company));
    }


    private String normalizeName(String raw) {
        return raw.trim().replaceAll("\\s+", " ");
    }

    private String trimToNull(String raw) {
        if (raw == null) {
            return null;
        }
        String trimmed = raw.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    private String normalizeAccountName(String raw) {
        String noAccent = Normalizer.normalize(raw.trim(), Normalizer.Form.NFD)
                .replaceAll("\\p{M}", "");
        return noAccent.toUpperCase().replaceAll("\\s+", " ");
    }

    private CompanyResponse toResponse(CompanyInfo company) {
        boolean configured = company.getBankBin() != null && !company.getBankBin().isBlank()
                && company.getBankAccountNo() != null && !company.getBankAccountNo().isBlank()
                && company.getBankAccountName() != null && !company.getBankAccountName().isBlank();
        return new CompanyResponse(
                company.getId(),
                company.getName(),
                company.getTaxCode(),
                company.getAddress(),
                company.getPhone(),
                company.getEmail(),
                company.getBankBin(),
                company.getBankAccountNo(),
                company.getBankAccountName(),
                configured,
                company.getBusinessType(),
                company.getVatMethod(),
                company.getMainIndustry());
    }
}
