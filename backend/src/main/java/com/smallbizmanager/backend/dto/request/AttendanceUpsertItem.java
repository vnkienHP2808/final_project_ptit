package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;

public record AttendanceUpsertItem(
        String employeeCode,
        LocalDate workDate,
        BigDecimal workAmount,
        BigDecimal otHours,
        String status,
        LocalTime checkIn,
        LocalTime checkOut,
        int lateMinutes,
        int earlyLeaveMinutes) {

    public AttendanceUpsertItem(
            String employeeCode,
            LocalDate workDate,
            BigDecimal workAmount,
            BigDecimal otHours,
            String status,
            LocalTime checkIn,
            LocalTime checkOut) {
        this(employeeCode, workDate, workAmount, otHours, status, checkIn, checkOut, 0, 0);
    }
}
