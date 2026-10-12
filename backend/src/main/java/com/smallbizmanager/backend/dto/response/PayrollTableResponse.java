package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.YearMonth;
import java.util.List;

// Bảng lương 1 kỳ: danh sách dòng + cảnh báo chung + tổng thực nhận
public record PayrollTableResponse(
    YearMonth month,
    boolean finalized,
    int employeeCount,
    BigDecimal totalNet,
    List<String> warnings,
    List<PayrollRowResponse> rows
) {}
