package com.smallbizmanager.backend.dto.response;

import java.util.List;

public record ProductDetailResponse(
    ProductSumary productSumary,
    List<ProductVariantSumary> productVariantSumaries,
    List<ProductImageResponse> images
) {

}
