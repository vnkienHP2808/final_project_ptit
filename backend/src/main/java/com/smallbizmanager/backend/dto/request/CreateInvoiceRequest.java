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
    @Size(min = 1, message = "Phải có ít nhất 1 phương thức thanh toán")
    List<@Valid PaymentRequest> payments,

    // chiết khấu mặc định theo nhóm khách hàng
    @DecimalMin(value = "0", message = "Chiết khấu nhóm % không được âm")
    @DecimalMax(value = "100", message = "Chiết khấu nhóm % tối đa 100%")
    BigDecimal groupDiscountRate,

    @DecimalMin(value = "0", message = "Chiết khấu nhóm tiền không được âm")
    BigDecimal groupDiscountAmount,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {
    public record InvoiceItemRequest(
        @NotNull(message = "Biến thể sản phẩm không được để trống")
        Long variantId,

        @NotNull(message = "Số lượng không được để trống")
        @DecimalMin(value = "0", inclusive = false, message = "Số lượng phải lớn hơn 0")
        BigDecimal quantity,

        @NotNull(message = "Giá bán không được để trống")
        @DecimalMin(value = "0", message = "Giá bán không được âm")
        BigDecimal unitPrice,

        // chiết khấu thủ công ghi đè (null = dùng group discount)
        @DecimalMin(value = "0", message = "Chiết khấu % không được âm")
        @DecimalMax(value = "50", message = "Chiết khấu thủ công tối đa 50%")
        BigDecimal discountRate,

        // tiền chiết khấu (ưu tiên nếu cả 2 có)
        @DecimalMin(value = "0", message = "Tiền chiết khấu không được âm")
        BigDecimal discountAmount,

        // cho return: chiết khấu nhóm đã áp dụng cho dòng này (FE đọc)
        BigDecimal appliedGroupDiscountRate,
        BigDecimal appliedGroupDiscountAmount
    ) {}

    public record PaymentRequest(
        @NotNull(message = "Hình thức thanh toán không được để trống")
        PaymentMethod method,

        @NotNull(message = "Số tiền thanh toán không được để trống")
        @DecimalMin(value = "0", inclusive = false, message = "Số tiền phải lớn hơn 0")
        BigDecimal amount,

        @Size(max = 100, message = "Số tham chiếu tối đa 100 ký tự")
        String referenceNo
    ) {}

    public CreateInvoiceRequest {
        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException("Phải có ít nhất 1 sản phẩm");
        }
        if (payments == null || payments.isEmpty()) {
            throw new IllegalArgumentException("Phải có ít nhất 1 phương thức thanh toán");
        }
        if (groupDiscountRate != null && groupDiscountAmount != null) {
            throw new IllegalArgumentException("Chỉ được dùng 1 trong 2: groupDiscountRate hoặc groupDiscountAmount");
        }
    }
}