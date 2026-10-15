package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

// Ghi nhận tháng đã đóng BHTN ngoài hệ thống (để trừ khi tính trợ cấp thôi/mất việc)
public record BhtnHistoryRequest(
    @NotNull(message = "Nhân viên không được để trống")
    Long employeeId,

    @NotNull(message = "Kỳ đóng không được để trống")
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period,

    @NotNull(message = "Tiền BHTN không được để trống")
    @DecimalMin(value = "0", message = "Tiền BHTN không được âm")
    BigDecimal amount,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {
}
