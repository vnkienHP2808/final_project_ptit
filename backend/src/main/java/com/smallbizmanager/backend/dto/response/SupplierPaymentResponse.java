package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.enums.SupplierPaymentKind;

public record SupplierPaymentResponse(
    Long id,
    String code,
    BigDecimal amount,
    PaymentMethod paymentMethod,
    LocalDate paymentDate,
    String note,
    // ORDER: trả nợ phiếu nhập / OPENING: trả nợ dư đầu kỳ
    SupplierPaymentKind kind
) {

}
