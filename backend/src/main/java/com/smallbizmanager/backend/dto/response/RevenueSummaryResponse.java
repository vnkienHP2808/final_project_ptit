package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.DashboardPeriod;

// Doanh thu + lợi nhuận theo kỳ (lợi nhuận = doanh thu - giá vốn - chi phí nhân sự).
// Chi phí nhân sự lấy bảng lương đã chốt, tháng chưa chốt thì tạm tính theo lương cơ bản.
public record RevenueSummaryResponse(
    DashboardPeriod period,
    LocalDate fromDate,
    LocalDate toDate,
    BigDecimal revenue,
    BigDecimal cogs,
    BigDecimal staffCost,
    BigDecimal profit,
    long orderCount
) {}
