package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.SalaryRuleKey;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateSalaryRuleRequest(

        @NotNull(message = "Loại quy tắc lương không được để trống")
        SalaryRuleKey ruleKey,

        @NotNull(message = "Giá trị quy tắc không được để trống")
        @DecimalMin(value = "0", message = "Giá trị quy tắc không được âm")
        BigDecimal ruleValue,

        @NotNull(message = "Ngày bắt đầu hiệu lực không được để trống")
        LocalDate effectiveFrom,

        LocalDate effectiveTo,

        @Size(max = 500, message = "Mô tả tối đa 500 ký tự")
        String description
) {
}
