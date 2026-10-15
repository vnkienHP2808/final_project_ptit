package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;

import com.smallbizmanager.backend.enums.AttendanceStatus;

public record AttendanceCellResponse(
        LocalDate date,
        BigDecimal workAmount,
        BigDecimal otHours,
        BigDecimal nightHours,
        BigDecimal nightOtHours,
        AttendanceStatus status,
        LocalTime checkIn,
        LocalTime checkOut,
        int lateMinutes,
        int earlyLeaveMinutes) {

    public AttendanceCellResponse(LocalDate date, BigDecimal workAmount, BigDecimal otHours,
            AttendanceStatus status) {
        this(date, workAmount, otHours, BigDecimal.ZERO, BigDecimal.ZERO, status, null, null, 0, 0);
    }
}
