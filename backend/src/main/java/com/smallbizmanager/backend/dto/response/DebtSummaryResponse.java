package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

// Phải thu = 0 vì hệ thống bán hàng thu tiền ngay, không còn công nợ khách hàng.
// Phải trả = dư đầu kỳ NCC + phiếu nhập COMPLETED còn nợ.
public record DebtSummaryResponse(
    BigDecimal totalReceivable,
    long receivableCount,
    BigDecimal totalPayable,
    long payableCount,
    BigDecimal payableOverdue
) {}
