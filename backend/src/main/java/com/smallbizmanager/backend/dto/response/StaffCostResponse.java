package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.YearMonth;

// Chi phí nhân sự trong tháng: ưu tiên tổng lương thực nhận từ bảng lương đã chốt,
// chưa chốt thì TẠM TÍNH bằng tổng lương cơ bản (estimated = true).
// Phần tạm tính mất hiệu lực khi UC "Tính lương" triển khai xong (ghi APPROVED/PAID vào payrolls).
public record StaffCostResponse(
    YearMonth month,
    long employeeCount,
    BigDecimal totalCost,
    boolean estimated
) {}
