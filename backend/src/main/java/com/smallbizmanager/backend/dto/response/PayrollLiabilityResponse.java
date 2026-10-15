package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

// Công nợ kỳ lương: phải trả 334 — đã chi theo phiếu — còn lại,
// kèm BH trích (338) và thuế TNCN giữ lại (3335) để nộp
public record PayrollLiabilityResponse(
    String period,
    BigDecimal grossIncome,
    BigDecimal insuranceEmployee,
    BigDecimal insuranceEmployer,
    BigDecimal pitWithheld,
    BigDecimal advanceSettled,
    BigDecimal totalNet,
    BigDecimal paid,
    BigDecimal remaining,
    String status
) {
}
