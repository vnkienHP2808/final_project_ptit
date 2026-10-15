package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;

// Nhập doanh số 1 ngày cho NV hưởng lương doanh thu (ghi đè theo cặp NV–ngày)
public record RevenueRecordRequest(
    @NotNull(message = "Nhân viên không được để trống")
    Long employeeId,

    @NotNull(message = "Ngày phát sinh không được để trống")
    LocalDate workDate,

    @NotNull(message = "Doanh số không được để trống")
    @DecimalMin(value = "0", message = "Doanh số không được âm")
    BigDecimal amount
) {
}
