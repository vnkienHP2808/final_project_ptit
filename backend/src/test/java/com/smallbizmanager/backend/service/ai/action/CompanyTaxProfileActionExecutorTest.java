package com.smallbizmanager.backend.service.ai.action;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.dto.request.UpdateTaxProfileRequest;
import com.smallbizmanager.backend.entity.CompanyInfo;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;
import com.smallbizmanager.backend.service.CompanyService;

import jakarta.validation.Validation;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

// Hồ sơ thuế: chỉ so và ghi các trường có trong "to"; ghi qua CompanyService với request đã kiểm hợp lệ
class CompanyTaxProfileActionExecutorTest {

    final ObjectMapper mapper = JsonMapper.builder().build();
    final CompanyInfoRepository companies = mock(CompanyInfoRepository.class);
    final CompanyService companyService = mock(CompanyService.class);
    final CompanyTaxProfileActionExecutor executor = new CompanyTaxProfileActionExecutor(companies, companyService,
            Validation.buildDefaultValidatorFactory().getValidator());

    JsonNode json(String text) {
        return mapper.readTree(text);
    }

    CompanyInfo company(String vatMethod, String industry) {
        CompanyInfo company = new CompanyInfo();
        company.setBusinessType("COMPANY");
        company.setVatMethod(vatMethod);
        company.setMainIndustry(industry);
        when(companies.findByIdForUpdate(1L)).thenReturn(Optional.of(company));
        return company;
    }

    ActionOutcome run(String from, String to) {
        return executor.change(json("{\"company_id\":1}"), json(from), json(to));
    }

    @Test
    void writesOnlyTheChangedFieldsKeepingTheOthers() {
        company("DIRECT", null);
        assertThat(run("{\"vat_method\":\"DIRECT\",\"main_industry\":null}",
                "{\"vat_method\":\"DEDUCTION\",\"main_industry\":\"Bán lẻ\"}").result())
                .isEqualTo(ActionOutcome.Result.DONE);
        verify(companyService).updateTaxProfile(eq(1L),
                eq(new UpdateTaxProfileRequest("COMPANY", "DEDUCTION", "Bán lẻ")));
    }

    @Test
    void alreadyTheNewValuesIsDoneAndOtherValuesAreStale() {
        company("DEDUCTION", null);
        assertThat(run("{\"vat_method\":\"DIRECT\"}", "{\"vat_method\":\"DEDUCTION\"}").result())
                .isEqualTo(ActionOutcome.Result.DONE);
        company("UNKNOWN", null);
        ActionOutcome stale = run("{\"vat_method\":\"DIRECT\"}", "{\"vat_method\":\"DEDUCTION\"}");
        assertThat(stale.result()).isEqualTo(ActionOutcome.Result.STALE);
        verify(companyService, never()).updateTaxProfile(any(), any());
    }

    @Test
    void anInvalidValueFailsWithoutWriting() {
        company("DIRECT", null);
        ActionOutcome failed = run("{\"vat_method\":\"DIRECT\"}", "{\"vat_method\":\"BOGUS\"}");
        assertThat(failed.result()).isEqualTo(ActionOutcome.Result.FAILED);
        verify(companyService, never()).updateTaxProfile(any(), any());
    }
}
