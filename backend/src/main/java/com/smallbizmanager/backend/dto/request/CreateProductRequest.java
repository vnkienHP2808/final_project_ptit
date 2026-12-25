package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateProductRequest(
    @NotNull(message = "Thông tin sản phẩm không được thiếu")
    @Valid
    CreateProduct productRequest,

    @NotEmpty(message = "Sản phẩm phải có ít nhất một biến thể")
    List<@Valid CreateProductVariant> createProductVariants
) {
    public record CreateProduct(
        @NotBlank(message = "Tên sản phẩm không được để trống")
        @Size(max = 255, message = "Tên sản phẩm tối đa 255 ký tự")
        String name,

        String description,

        Long categoryId,

        @NotBlank(message = "Đơn vị tính không được để trống")
        @Size(max = 50, message = "Đơn vị tính tối đa 50 ký tự")
        String unit,

        @NotNull(message = "Mức thuế không được để trống")
        Long taxCategoryId
    ) {
    };

    public record CreateProductVariant(
        @NotBlank(message = "SKU không được để trống")
        @Size(max = 50, message = "SKU tối đa 50 ký tự")
        String sku,

        @Size(max = 50, message = "Mã vạch tối đa 50 ký tự")
        @NotBlank(message = "Mã vạch không được để trống")
        String barcode,

        @NotBlank(message = "Tên biến thể không được để trống")
        @Size(max = 255, message = "Tên biến thể tối đa 255 ký tự")
        String variantName,

        Map<String, Object> attributes,

        @NotNull(message = "Giá nhập không được để trống")
        @DecimalMin(value = "0", message = "Giá nhập không được âm")
        BigDecimal costPrice,

        @NotNull(message = "Giá bán không được để trống")
        @DecimalMin(value = "0", message = "Giá bán không được âm")
        BigDecimal salePrice,

        @DecimalMin(value = "0", message = "Tồn tối thiểu không được âm")
        BigDecimal minimumStock
    ) {
    }
}
