package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.InvoiceStatus;

public record BankTransactionDetail(
    BankTransactionSummary bankTransactionSummary,
    String invoiceCode,
    InvoiceStatus invoiceStatus,
    BigDecimal invoiceTotalAmount
) {

}
