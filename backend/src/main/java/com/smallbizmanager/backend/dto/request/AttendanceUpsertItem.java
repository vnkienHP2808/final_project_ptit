package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

public record AttendanceUpsertItem(
        String employeeCode,
        LocalDate workDate,
        BigDecimal workAmount,
        BigDecimal otHours,
        String status,
        // số dòng gốc trong file Excel (preview trả về, confirm gửi lại để báo lỗi đúng dòng);
        // nhập tay hoặc không gửi thì đánh số theo danh sách gửi lên
        Integer rowNumber) {

    public AttendanceUpsertItem(String employeeCode, LocalDate workDate, BigDecimal workAmount,
            BigDecimal otHours, String status) {
        this(employeeCode, workDate, workAmount, otHours, status, null);
    }
}
