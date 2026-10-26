package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.YearMonth;

// Chi phí nhân sự trong tháng: ưu tiên tổng lương thực nhận từ bảng lương đã chốt,
// chưa chốt thì tạm tính bằng tổng lương cơ bản (estimated = true).
public record StaffCostResponse(
    YearMonth month,
    long employeeCount,
    BigDecimal totalCost,
    boolean estimated
) {}
