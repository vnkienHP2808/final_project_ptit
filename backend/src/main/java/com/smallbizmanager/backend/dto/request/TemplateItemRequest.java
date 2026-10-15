package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

// Khoản lương trong mẫu bảng lương
public record TemplateItemRequest(
    @NotNull(message = "Mẫu không được để trống")
    Long templateId,

    @NotNull(message = "Mã khoản không được để trống")
    @NotBlank(message = "Mã khoản không được để trống")
    @Size(max = 50, message = "Mã khoản tối đa 50 ký tự")
    String code,

    @NotNull(message = "Tên khoản không được để trống")
    @NotBlank(message = "Tên khoản không được để trống")
    @Size(max = 200, message = "Tên khoản tối đa 200 ký tự")
    String name,

    @NotNull(message = "Số tiền mặc định không được để trống")
    @DecimalMin(value = "0", message = "Số tiền mặc định không được âm")
    BigDecimal defaultAmount,

    Boolean taxable,

    Boolean insurable
) {
}
