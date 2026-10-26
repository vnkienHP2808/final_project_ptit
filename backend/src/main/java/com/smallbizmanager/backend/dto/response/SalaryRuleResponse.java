package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.SalaryRuleKey;
import com.smallbizmanager.backend.enums.SalaryRuleType;
import com.smallbizmanager.backend.enums.SalaryRuleUnit;

public record SalaryRuleResponse(
        Long id,
        SalaryRuleType ruleType,
        SalaryRuleKey ruleKey,
        String label,
        BigDecimal ruleValue,
        SalaryRuleUnit unit,
        LocalDate effectiveFrom,
        LocalDate effectiveTo,
        String description
) {
}
