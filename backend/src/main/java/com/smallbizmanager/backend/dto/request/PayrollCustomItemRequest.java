package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

// Khoản lương tùy chỉnh của nhân viên trong kỳ: từ mẫu (templateItemId) hoặc nhập tự do
public record PayrollCustomItemRequest(
    @NotNull(message = "Nhân viên không được để trống")
    Long employeeId,

    @NotNull(message = "Kỳ không được để trống")
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period,

    Long templateItemId,

    @Size(max = 50, message = "Mã khoản tối đa 50 ký tự")
    String code,

    @Size(max = 200, message = "Tên khoản tối đa 200 ký tự")
    String name,

    @NotNull(message = "Số tiền không được để trống")
    @DecimalMin(value = "0", inclusive = false, message = "Số tiền phải lớn hơn 0")
    BigDecimal amount,

    Boolean taxable,

    Boolean insurable
) {
}
