package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.DashboardPeriod;

// Doanh thu + lợi nhuận theo kỳ (lợi nhuận = doanh thu - giá vốn - chi phí nhân sự)
// Chi phí nhân sự trong kỳ được quy đổi theo ngày từ tổng lương tháng hiện tại
// (hệ thống chưa có bảng lịch sử lương nên tạm coi headcount hiện tại là hằng số trong kỳ)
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
