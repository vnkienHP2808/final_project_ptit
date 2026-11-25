package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.when;

import java.util.Optional;
import java.util.Set;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.request.UpdateTaxProfileRequest;
import com.smallbizmanager.backend.dto.response.CompanyResponse;
import com.smallbizmanager.backend.entity.CompanyInfo;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;

/** Hồ sơ thuế của công ty (loại hình, phương pháp GTGT, ngành nghề): Trợ lý AI dùng chung cho mọi tài khoản. */
@ExtendWith(MockitoExtension.class)
class CompanyServiceTest {

    @Mock
    CompanyInfoRepository companyInfoRepository;

    CompanyService companyService;
    CompanyInfo company;

    @BeforeEach
    void setUp() {
        companyService = new CompanyService(companyInfoRepository);
        company = new CompanyInfo();
        company.setId(1L);
        company.setName("Siêu thị Mini");
        company.setTaxCode("0101234567");
        lenient().when(companyInfoRepository.findById(1L)).thenReturn(Optional.of(company));
    }

    private UpdateTaxProfileRequest request(String businessType, String vatMethod, String industry) {
        return new UpdateTaxProfileRequest(businessType, vatMethod, industry);
    }

    @Test
    void savesTheTaxProfileAndReturnsIt() {
        when(companyInfoRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        CompanyResponse res = companyService.updateTaxProfile(1L, request("COMPANY", "DEDUCTION", "  Bán lẻ  "));

        assertEquals("COMPANY", res.businessType());
        assertEquals("DEDUCTION", res.vatMethod());
        assertEquals("Bán lẻ", res.mainIndustry());
    }

    @Test
    void blankIndustryClearsItAndTheGeneralInfoIsUntouched() {
        company.setPhone("12345");  // dữ liệu cũ không hợp lệ không chặn việc lưu hồ sơ thuế
        company.setMainIndustry("Bán lẻ");
        when(companyInfoRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        CompanyResponse cleared = companyService.updateTaxProfile(1L, request("HOUSEHOLD", "DIRECT", "   "));
        assertNull(cleared.mainIndustry());
        assertEquals("HOUSEHOLD", cleared.businessType());
        assertEquals("12345", cleared.phone());
    }

    @Test
    void rejectsUnknownCodes() {
        try (var factory = Validation.buildDefaultValidatorFactory()) {
            Validator validator = factory.getValidator();
            Set<ConstraintViolation<UpdateTaxProfileRequest>> bad = validator.validate(request("LLC", "VAT", null));
            assertEquals(2, bad.size());
            assertTrue(validator.validate(request("HOUSEHOLD", "DIRECT", "Ăn uống")).isEmpty());
        }
    }
}
