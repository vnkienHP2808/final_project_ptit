package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.util.List;

import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateInvoiceRequest(
    Long customerId,

    @NotNull(message = "Kho xuất không được để trống")
    Long warehouseId,

    @NotNull(message = "Loại hóa đơn không được để trống")
    InvoiceType type,

    @NotNull(message = "Giỏ hàng không được rỗng")
    @Size(min = 1, message = "Phải có ít nhất 1 sản phẩm")
    List<@Valid InvoiceItemRequest> items,

    @NotNull(message = "Thông tin thanh toán không được để trống")
    PaymentMethod paymentMethod
) {
    public record InvoiceItemRequest(
        @NotNull(message = "Biến thể sản phẩm không được để trống")
        Long variantId,

        @NotNull(message = "Số lượng không được để trống")
        @DecimalMin(value = "0", inclusive = false, message = "Số lượng phải lớn hơn 0")
        BigDecimal quantity,

        // Chiết khấu thủ công ghi đè (null = dùng group discount của khách)
        @DecimalMin(value = "0", message = "Chiết khấu % không được âm")
        @DecimalMax(value = "50", message = "Chiết khấu thủ công tối đa 50%")
        BigDecimal discountRate
    ) {}

    public CreateInvoiceRequest {
        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException("Phải có ít nhất 1 sản phẩm");
        }
    }
}