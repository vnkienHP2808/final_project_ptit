package com.smallbizmanager.backend.dto.request;

import java.time.LocalDate;

import com.smallbizmanager.backend.enums.TerminationReason;

import jakarta.validation.constraints.NotNull;

// Đầu vào tính trợ cấp thôi việc / mất việc (Đ46–Đ47 BLLĐ)
public record TerminationBenefitRequest(
    @NotNull(message = "Nhân viên không được để trống")
    Long employeeId,

    @NotNull(message = "Ngày chấm dứt không được để trống")
    LocalDate endDate,

    @NotNull(message = "Lý do chấm dứt không được để trống")
    TerminationReason reason
) {
}
