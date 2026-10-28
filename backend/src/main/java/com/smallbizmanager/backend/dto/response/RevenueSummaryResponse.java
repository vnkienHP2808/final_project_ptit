package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.DashboardPeriod;

public record RevenueSummaryResponse(
    DashboardPeriod period,
    LocalDate fromDate,
    LocalDate toDate,
    BigDecimal revenue,
    BigDecimal cogs,
    BigDecimal staffCost,
    BigDecimal profit,
    long orderCount,
    PreviousPeriodResponse previous
) {
    public record PreviousPeriodResponse(
        LocalDate fromDate,
        LocalDate toDate,
        BigDecimal revenue,
        BigDecimal profit,
        long orderCount
    ) {}
}
