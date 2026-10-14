package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;


@JsonIgnoreProperties(ignoreUnknown = true)
public record SePayWebhookRequest(
    String gateway,
    String transactionDate,
    String accountNumber,

    String transferType,
    BigDecimal transferAmount,
    
    String code,
    String content,
    // mã tham chiếu ngân hàng (giữ để tra cứu, KHÔNG dùng chống trùng)
    String referenceCode,
    // id giao dịch của SePay — khóa chống retry xử lý 2 lần
    Long id,
    String description
) {
}
