package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

// Biểu đồ doanh thu theo ngày (ngày không có đơn vẫn trả về với giá trị 0).
public record RevenueChartResponse(
    int days,
    List<DailyPointResponse> points
) {
    public record DailyPointResponse(
        LocalDate date,
        BigDecimal revenue,
        BigDecimal profit,
        long orderCount
    ) {}
}
