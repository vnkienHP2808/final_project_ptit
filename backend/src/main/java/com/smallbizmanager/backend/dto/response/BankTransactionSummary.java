package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDateTime;

import com.smallbizmanager.backend.enums.BankTransactionStatus;

public record BankTransactionSummary(
    Long id,
    String referenceCode,
    String accountNumber,
    BigDecimal amount,
    String content,
    String paymentCode,
    LocalDateTime bankTime,
    BankTransactionStatus status,
    String note,
    Long invoiceId
) {

}
