package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

// Ghi nhận tạm ứng lương trong kỳ (quyết toán trừ vào thực nhận cùng kỳ)
public record AdvanceRequest(
    @NotNull(message = "Nhân viên không được để trống")
    Long employeeId,

    @NotNull(message = "Kỳ ứng không được để trống")
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period,

    @NotNull(message = "Tiền tạm ứng không được để trống")
    @DecimalMin(value = "0", message = "Tiền tạm ứng không được âm")
    BigDecimal amount,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {
}
