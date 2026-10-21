package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

// Gửi cả danh sách ngày lễ của tháng: ngày nào không còn trong danh sách
// là bỏ tick (xóa lịch lễ). Ngày lễ vẫn được tính 1 công hưởng nguyên lương
// (Điều 112 BLLĐ 2019) cho mọi nhân viên đang làm.
public record AttendanceHolidayRequest(
        @NotBlank(message = "Vui lòng chọn tháng chấm công") String month,
        @NotNull(message = "Danh sách ngày lễ không được để trống")
        @Valid List<AttendanceHolidayItem> holidays) {
}
