package com.smallbizmanager.backend.dto.response;
 
import java.math.BigDecimal;
import java.time.Instant;
 
public record InitTransferResponse(
    Long invoiceId,
    String invoiceCode,
    String qrPayload,
    BigDecimal amount,
    BigDecimal totalAmount,
    String description,
    Instant expiresAt
) {
}