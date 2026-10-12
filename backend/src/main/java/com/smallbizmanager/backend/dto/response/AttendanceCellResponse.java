package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.AttendanceStatus;

public record AttendanceCellResponse(
        LocalDate date,
        BigDecimal workAmount,
        BigDecimal otHours,
        AttendanceStatus status) {
}
