package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

// Nhập sản lượng 1 mã sản phẩm/công việc trong 1 ngày cho NV hưởng lương sản phẩm
public record ProductionRecordRequest(
    @NotNull(message = "Nhân viên không được để trống")
    Long employeeId,

    @NotNull(message = "Ngày sản xuất không được để trống")
    LocalDate workDate,

    @NotBlank(message = "Mã sản phẩm/công việc không được để trống")
    @Size(max = 50, message = "Mã sản phẩm tối đa 50 ký tự")
    String itemCode,

    @Size(max = 255, message = "Tên sản phẩm tối đa 255 ký tự")
    String itemName,

    @NotNull(message = "Số lượng không được để trống")
    @DecimalMin(value = "0", message = "Số lượng không được âm")
    BigDecimal quantity,

    @NotNull(message = "Đơn giá không được để trống")
    @DecimalMin(value = "0", message = "Đơn giá không được âm")
    BigDecimal unitPrice
) {
}
