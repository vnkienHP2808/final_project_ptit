package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.PaymentTerm;
import com.smallbizmanager.backend.enums.SupplierStatus;

public record SupplierResponse(
    Long id,
    String code,
    String name,
    String taxCode,
    String phone,
    String email,
    String address,
    String contactPerson,
    PaymentTerm paymentTerm,
    BigDecimal openingBalance,
    SupplierStatus status,

    BigDecimal debt
) {

}
