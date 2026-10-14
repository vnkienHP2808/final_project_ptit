package com.smallbizmanager.backend.dto;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import com.smallbizmanager.backend.dto.response.InvoiceDetailResponse;
import com.smallbizmanager.backend.entity.Customer;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.entity.Warehouse;

public record ValidatedCart(
    Warehouse warehouse,
    Customer customer,
    Map<Long, ProductVariant> variantMap,
    List<InvoiceItemCalc> itemCalcs,
    BigDecimal subtotal,
    BigDecimal totalDiscount,
    BigDecimal totalTax,
    BigDecimal grandTotal,
    List<InvoiceDetailResponse.StockWarningResponse> stockWarnings
) {

}
