package com.smallbizmanager.backend.dto.request;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

// standardDays = null: bỏ giá trị sửa tay, tính lại theo lịch nghỉ hằng tuần
// (số ngày trong tháng - số ngày nghỉ tuần).
public record AttendanceStandardDaysRequest(
        @NotBlank(message = "Vui lòng chọn tháng chấm công")
        String month,
        @Min(value = 1, message = "Ngày công chuẩn từ 1 đến 31")
        @Max(value = 31, message = "Ngày công chuẩn từ 1 đến 31")
        Integer standardDays) {
}
