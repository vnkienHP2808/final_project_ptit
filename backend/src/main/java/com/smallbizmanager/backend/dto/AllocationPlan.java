package com.smallbizmanager.backend.dto;

import java.math.BigDecimal;

import com.smallbizmanager.backend.entity.PurchaseOrder;

public record AllocationPlan(
    PurchaseOrder purchaseOrder,
    BigDecimal amount
) {

}
