package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.BonusType;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

// Ghi nhận thưởng kỳ (cộng vào tổng thu nhập chịu thuế, không đóng BHXH)
public record BonusRequest(
    @NotNull(message = "Nhân viên không được để trống")
    Long employeeId,

    @NotNull(message = "Kỳ thưởng không được để trống")
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period,

    BonusType bonusType,

    @NotNull(message = "Tiền thưởng không được để trống")
    @DecimalMin(value = "0", message = "Tiền thưởng không được âm")
    BigDecimal amount,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {
}
