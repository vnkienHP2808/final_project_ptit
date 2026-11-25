package com.smallbizmanager.backend.service.ai.action;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.UpdateTaxProfileRequest;
import com.smallbizmanager.backend.entity.CompanyInfo;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;
import com.smallbizmanager.backend.service.CompanyService;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import tools.jackson.databind.JsonNode;

@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class CompanyTaxProfileActionExecutor implements AiActionExecutor {

    CompanyInfoRepository companyInfoRepository;
    CompanyService companyService;
    Validator validator;

    @Override
    public String kind() {
        return "update_company_tax_profile";
    }

    static String text(JsonNode node, String field) {
        JsonNode value = node.get(field);
        return value == null || value.isNull() ? null : value.asString();
    }

    static Map<String, String> current(CompanyInfo company) {
        Map<String, String> values = new LinkedHashMap<>();
        values.put("business_type", company.getBusinessType());
        values.put("vat_method", company.getVatMethod());
        values.put("main_industry", company.getMainIndustry());
        return values;
    }

    @Override
    @Transactional
    public ActionOutcome change(JsonNode target, JsonNode from, JsonNode to) {
        long companyId = target.get("company_id").asLong();
        CompanyInfo company = companyInfoRepository.findByIdForUpdate(companyId).orElse(null);
        if (company == null) {
            return ActionOutcome.failed("Chưa có hồ sơ công ty #" + companyId);
        }
        Map<String, String> now = current(company);
        Set<String> fields = to.propertyNames().stream().collect(Collectors.toSet());
        if (fields.stream().allMatch(f -> Objects.equals(now.get(f), text(to, f)))) {
            return ActionOutcome.done();
        }
        if (!fields.stream().allMatch(f -> Objects.equals(now.get(f), text(from, f)))) {
            return ActionOutcome.stale("Hồ sơ thuế đã được sửa sau khi đề xuất");
        }
        Map<String, String> next = new LinkedHashMap<>(now);
        fields.forEach(f -> next.put(f, text(to, f)));
        UpdateTaxProfileRequest request = new UpdateTaxProfileRequest(next.get("business_type"),
                next.get("vat_method"), next.get("main_industry"));
        Set<ConstraintViolation<UpdateTaxProfileRequest>> violations = validator.validate(request);
        if (!violations.isEmpty()) {
            return ActionOutcome.failed(violations.iterator().next().getMessage());
        }
        companyService.updateTaxProfile(companyId, request);
        return ActionOutcome.done();
    }
}
