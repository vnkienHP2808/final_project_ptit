package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalTime;

public record WorkShiftResponse(
        Long id,
        String name,
        LocalTime workStart,
        LocalTime workEnd,
        LocalTime lunchStart,
        LocalTime lunchEnd,
        BigDecimal standardHours,
        BigDecimal halfDayHours,
        int graceLateMinutes,
        int otMinMinutes,
        boolean isDefault,
        long employeeCount) {
}
