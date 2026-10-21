package com.smallbizmanager.backend.dto.response;

import java.time.DayOfWeek;
import java.util.List;

public record AttendanceTableResponse(
        String month,
        int daysInMonth,
        // true khi tháng đã có bảng lương APPROVED/PAID (khóa, không sửa công)
        boolean locked,
        // ngày công chuẩn: tự tính = số ngày trong tháng - ngày nghỉ hằng tuần,
        // người dùng có thể sửa tay; lễ vẫn tính công nên không bị trừ
        int standardDays,
        // các thứ nghỉ hằng tuần đang áp dụng (Điều 111 BLLĐ 2019)
        List<DayOfWeek> weeklyRestDays,
        // ngày lễ/Tết của tháng, vẫn được tính 1 công hưởng nguyên lương (Điều 112)
        List<AttendanceHolidayResponse> holidays,
        List<AttendanceRowResponse> rows,
        List<String> warnings) {
}
