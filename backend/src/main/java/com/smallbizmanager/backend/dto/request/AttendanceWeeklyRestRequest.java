package com.smallbizmanager.backend.dto.request;

import java.time.DayOfWeek;
import java.util.List;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

// Cấu hình nghỉ hằng tuần cố định của công ty (Điều 111 BLLĐ 2019).
// Ví dụ chỉ nghỉ Chủ nhật: ["SUNDAY"]; nghỉ cả thứ Bảy và Chủ nhật:
// ["SATURDAY", "SUNDAY"]. Áp dụng cho mọi tháng chưa chốt lương.
public record AttendanceWeeklyRestRequest(
        @NotNull(message = "Vui lòng chọn ngày nghỉ hằng tuần")
        @Size(min = 1, max = 7, message = "Ngày nghỉ hằng tuần phải từ 1 đến 7 thứ")
        List<DayOfWeek> weeklyRestDays) {
}
