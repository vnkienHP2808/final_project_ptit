package com.smallbizmanager.backend.dto.response;

import java.time.LocalDate;

public record AttendanceHolidayResponse(LocalDate date, String name) {
}
