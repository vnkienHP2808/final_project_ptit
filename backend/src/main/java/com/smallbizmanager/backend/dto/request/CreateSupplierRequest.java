package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.PaymentTerm;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateSupplierRequest(

    @NotBlank(message = "Tên nhà cung cấp không được để trống")
    @Size(max = 255, message = "Tên nhà cung cấp không được vượt quá 255 ký tự")
    String name,

    @Size(max = 20, message = "Mã số thuế không được vượt quá 20 ký tự")
    @Pattern(
        regexp = "^\\d{10}(\\d{3})?$",
        message = "Mã số thuế phải là 10 hoặc 13 số"
    )
    String taxCode,

    @Size(max = 500, message = "Địa chỉ không được vượt quá 500 ký tự")
    String address,

    @Pattern(
        regexp = "^0\\d{9}$",
        message = "Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0"
    )
    String phone,

    @Email(message = "Email không hợp lệ")
    @Size(max = 100, message = "Email không được vượt quá 100 ký tự")
    String email,

    @Size(max = 255, message = "Người liên hệ không được vượt quá 255 ký tự")
    String contactPerson,

    @NotNull(message = "Điều khoản thanh toán không được để trống")
    PaymentTerm paymentTerm,

    @NotNull(message = "Số dư đầu kỳ không được để trống")
    @DecimalMin(
        value = "0.00",
        inclusive = true,
        message = "Số dư đầu kỳ không được nhỏ hơn 0"
    )
    BigDecimal openingBalance

) {
}