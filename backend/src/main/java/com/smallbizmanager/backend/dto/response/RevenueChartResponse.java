package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import com.smallbizmanager.backend.enums.ChartGranularity;

public record RevenueChartResponse(
    int days,
    ChartGranularity granularity,
    LocalDate fromDate,
    LocalDate toDate,
    BigDecimal totalRevenue,
    // Lợi nhuận cả kỳ, tính cùng công thức với thẻ doanh thu: doanh thu - giá vốn - chi phí nhân sự
    BigDecimal totalProfit,
    long totalOrders,
    List<DailyPointResponse> points
) {
    // date là ngày của điểm (granularity = DAY) hoặc ngày đầu của tháng trong kỳ (granularity = MONTH)
    public record DailyPointResponse(
        LocalDate date,
        BigDecimal revenue,
        BigDecimal profit,
        long orderCount
    ) {}
}
