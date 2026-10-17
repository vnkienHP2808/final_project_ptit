package com.smallbizmanager.backend.dto.request;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record AttendanceStandardDaysRequest(
        @NotBlank(message = "Vui lòng chọn tháng chấm công") String month,
        @NotNull(message = "Ngày công chuẩn không được để trống")
        @Min(value = 1, message = "Ngày công chuẩn từ 1 đến 31")
        @Max(value = 31, message = "Ngày công chuẩn từ 1 đến 31")
        Integer standardDays) {
}
