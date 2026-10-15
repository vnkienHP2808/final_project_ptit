package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;

public record AttendanceUpsertItem(
        String employeeCode,
        LocalDate workDate,
        BigDecimal workAmount,
        BigDecimal otHours,
        // Giờ làm đêm thường + giờ OT đêm (tập con của otHours), null = 0
        BigDecimal nightHours,
        BigDecimal nightOtHours,
        String status,
        LocalTime checkIn,
        LocalTime checkOut,
        // null = 0 (client cũ không gửi)
        Integer lateMinutes,
        Integer earlyLeaveMinutes) {

    public AttendanceUpsertItem(
            String employeeCode,
            LocalDate workDate,
            BigDecimal workAmount,
            BigDecimal otHours,
            String status,
            LocalTime checkIn,
            LocalTime checkOut) {
        this(employeeCode, workDate, workAmount, otHours, BigDecimal.ZERO, BigDecimal.ZERO,
                status, checkIn, checkOut, 0, 0);
    }

    public AttendanceUpsertItem(
            String employeeCode,
            LocalDate workDate,
            BigDecimal workAmount,
            BigDecimal otHours,
            BigDecimal nightHours,
            BigDecimal nightOtHours,
            String status,
            LocalTime checkIn,
            LocalTime checkOut) {
        this(employeeCode, workDate, workAmount, otHours, nightHours, nightOtHours,
                status, checkIn, checkOut, 0, 0);
    }
}
