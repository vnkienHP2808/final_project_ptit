package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.SeveranceType;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

// Ghi nhận lần chi trợ cấp thôi/mất việc (lần sau trừ thời gian đã hưởng)
public record SeverancePaymentRequest(
    @NotNull(message = "Nhân viên không được để trống")
    Long employeeId,

    SeveranceType benefitType,

    @NotNull(message = "Ngày chi không được để trống")
    LocalDate paidDate,

    @NotNull(message = "Số tháng đã tính không được để trống")
    @Min(value = 0, message = "Số tháng đã tính không được âm")
    Integer coveredMonths,

    @NotNull(message = "Tiền trợ cấp không được để trống")
    @DecimalMin(value = "0", message = "Tiền trợ cấp không được âm")
    BigDecimal amount,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {
}
