package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.PaymentMethod;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

// Phiếu chi trả lương trong kỳ (không vượt số còn phải trả)
public record PaymentVoucherRequest(
    @NotNull(message = "Kỳ không được để trống")
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period,

    @NotNull(message = "Số tiền không được để trống")
    @DecimalMin(value = "0", inclusive = false, message = "Số tiền chi phải lớn hơn 0")
    BigDecimal amount,

    PaymentMethod method,

    LocalDate paidDate,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {
}
