package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;

import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.enums.DayType;

public record AttendanceCellResponse(
        LocalDate date,
        BigDecimal workAmount,
        BigDecimal otHours,
        AttendanceStatus status,
        LocalTime checkIn,
        LocalTime checkOut,
        int lateMinutes,
        int earlyLeaveMinutes,
        // phân biệt ngày thường / nghỉ hằng tuần / ngày lễ để FE tô màu, khóa ô
        DayType dayType) {

    public AttendanceCellResponse(LocalDate date, BigDecimal workAmount, BigDecimal otHours,
            AttendanceStatus status) {
        this(date, workAmount, otHours, status, null, null, 0, 0, DayType.NORMAL);
    }
}
