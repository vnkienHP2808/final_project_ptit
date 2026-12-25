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
    PreviousPeriodResponse previous,
    // true: doanh thu gồm thuế GTGT (phương pháp trực tiếp trên doanh thu); false: chưa gồm (khấu trừ hoặc chưa khai)
    boolean revenueIncludesVat,
    // DEDUCTION | DIRECT | UNKNOWN, lấy từ hồ sơ thuế của công ty
    String vatMethod
) {
    public record PreviousPeriodResponse(
        LocalDate fromDate,
        LocalDate toDate,
        BigDecimal revenue,
        BigDecimal profit,
        long orderCount
    ) {}
}
