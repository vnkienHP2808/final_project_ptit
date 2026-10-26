package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Size;

// - field product null/bỏ trống thì giữ nguyên
// - variants: id != null -> sửa dòng hiện có, id == null -> thêm dòng mới
// - deleteVariantIds: vảiant cần xóa (xóa mềm thôi sợ có cái ngta mua rồi)
public record UpdateProductRequest(

    @Size(max = 255, message = "Tên sản phẩm tối đa 255 ký tự")
    String name,

    String description,

    Long categoryId,

    @Size(max = 50, message = "Đơn vị tính tối đa 50 ký tự")
    String unit,

    Long taxCategoryId,

    List<@Valid VariantUpdate> variants,

    List<Long> deleteVariantIds,

    List<Long> deleteImageIds,

    // - tạo mới: ảnh upload đầu tiên thành đại diện
    // - sửa: xóa mất đại diện thì ảnh cũ nhất còn lại lên thay
    Long primaryImageId
) {
    public record VariantUpdate(
        Long id,

        @Size(max = 50, message = "SKU tối đa 50 ký tự")
        String sku,

        @Size(max = 50, message = "Mã vạch tối đa 50 ký tự")
        String barcode,

        @Size(max = 255, message = "Tên biến thể tối đa 255 ký tự")
        String variantName,

        Map<String, Object> attributes,

        @DecimalMin(value = "0", message = "Giá nhập không được âm")
        BigDecimal costPrice,

        @DecimalMin(value = "0", message = "Giá bán không được âm")
        BigDecimal salePrice,

        @DecimalMin(value = "0", message = "Tồn tối thiểu không được âm")
        BigDecimal minimumStock
    ) {}
}
