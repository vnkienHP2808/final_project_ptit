package com.smallbizmanager.backend.dto.request;

import java.time.LocalDate;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

// Một ngày lễ được tick trong bảng công tháng.
// Tên bắt buộc để lưu lịch sử (VD: "Quốc khánh 2/9", "Tết Nguyên đán").
public record AttendanceHolidayItem(
        @NotNull(message = "Ngày lễ không được để trống") LocalDate date,
        @NotBlank(message = "Tên ngày lễ không được để trống")
        @Size(max = 100, message = "Tên ngày lễ tối đa 100 ký tự") String name) {
}
