package com.smallbizmanager.backend.dto.response;

import com.smallbizmanager.backend.enums.BankTransactionStatus;

public record BankWebhookResult(
    BankTransactionStatus status,
    String txnId,
    String invoiceCode,
    String message
) {
}
