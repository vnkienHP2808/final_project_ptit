package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;

public record PayrollUpdateRequest(
        @DecimalMin(value = "0", message = "Phụ cấp không được âm")
        BigDecimal allowance,

        @DecimalMin(value = "0", message = "Thưởng/bổ sung không được âm")
        BigDecimal bonus,

        @DecimalMin(value = "0", message = "Khấu trừ khác không được âm")
        BigDecimal otherDeduction) {
}
