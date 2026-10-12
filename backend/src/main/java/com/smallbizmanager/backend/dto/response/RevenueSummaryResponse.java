package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.DashboardPeriod;

// Doanh thu + lợi nhuận theo kỳ (lợi nhuận = doanh thu - giá vốn; chưa có module chi phí nên expense = 0)
public record RevenueSummaryResponse(
    DashboardPeriod period,
    LocalDate fromDate,
    LocalDate toDate,
    BigDecimal revenue,
    BigDecimal cogs,
    BigDecimal profit,
    long orderCount
) {}
