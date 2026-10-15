package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

// Chấm điểm KPI tháng: nhập điểm (0–100); bỏ trống tiền thì tự tính điểm × đơn giá điểm
public record KpiRecordRequest(
    @NotNull(message = "Nhân viên không được để trống")
    Long employeeId,

    @NotNull(message = "Kỳ không được để trống")
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period,

    @NotNull(message = "Điểm KPI không được để trống")
    @DecimalMin(value = "0", message = "Điểm KPI phải từ 0 đến 100")
    @DecimalMax(value = "100", message = "Điểm KPI phải từ 0 đến 100")
    BigDecimal score,

    @DecimalMin(value = "0", message = "Tiền thưởng KPI không được âm")
    BigDecimal amount,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {
}
