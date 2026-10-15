package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;

// Sửa thủ công dòng lương DRAFT (bước 17): trường nào null thì giữ nguyên.
// reason bắt buộc (ngoại lệ 17.1), mỗi trường đổi đều ghi 1 dòng log.
public record PayrollUpdateRequest(
    @DecimalMin(value = "0", message = "Lương cơ bản không được âm")
    BigDecimal baseSalary,

    @DecimalMin(value = "0", message = "Lương chính không được âm")
    BigDecimal attendanceSalary,

    @DecimalMin(value = "0", message = "Tiền tăng ca không được âm")
    BigDecimal otAmount,

    @DecimalMin(value = "0", message = "Lương lễ, Tết không được âm")
    BigDecimal holidayAmount,

    @DecimalMin(value = "0", message = "Lương cuối tuần không được âm")
    BigDecimal weekendAmount,

    @DecimalMin(value = "0", message = "Phụ trội làm đêm không được âm")
    BigDecimal nightAmount,

    @DecimalMin(value = "0", message = "Phụ cấp không được âm")
    BigDecimal allowance,

    @DecimalMin(value = "0", message = "Giảm trừ khác không được âm")
    BigDecimal otherDeduction,

    // Lương ngừng việc sửa tay (Đ99); null = giữ nguyên
    @DecimalMin(value = "0", message = "Lương ngừng việc không được âm")
    BigDecimal stoppageAmount,

    // % hoàn thành khoán 0–100 (lương khoán = mức khoán × %); null = giữ nguyên
    @DecimalMin(value = "0", message = "% hoàn thành không được âm")
    BigDecimal contractCompletion,

    @NotBlank(message = "Sửa lương phải nhập lý do")
    String reason
) {
}
