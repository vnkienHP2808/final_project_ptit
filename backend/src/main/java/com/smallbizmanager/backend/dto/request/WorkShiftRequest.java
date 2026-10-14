package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalTime;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record WorkShiftRequest(
        @NotBlank(message = "Tên ca không được để trống")
        @Size(max = 100, message = "Tên ca tối đa 100 ký tự")
        String name,

        @NotNull(message = "Giờ bắt đầu không được để trống")
        LocalTime workStart,

        @NotNull(message = "Giờ kết thúc không được để trống")
        LocalTime workEnd,

        LocalTime lunchStart,

        LocalTime lunchEnd,

        @DecimalMin(value = "0.1", message = "Giờ chuẩn phải lớn hơn 0")
        BigDecimal standardHours,

        @DecimalMin(value = "0.1", message = "Giờ nửa ngày phải lớn hơn 0")
        BigDecimal halfDayHours,

        @Min(value = 0, message = "Phút trễ cho phép không được âm")
        Integer graceLateMinutes,

        @Min(value = 0, message = "Ngưỡng OT không được âm")
        Integer otMinMinutes,

        Boolean isDefault) {
}
