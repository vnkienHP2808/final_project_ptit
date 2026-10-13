package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record InitTransferResponse(
    Long invoiceId,
    String invoiceCode,
    String qrPayload,
    BigDecimal amount,
    LocalDateTime expiresAt
) {
}
