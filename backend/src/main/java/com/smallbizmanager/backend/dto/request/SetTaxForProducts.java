package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.constraints.NotEmpty;

public record SetTaxForProducts(
    @NotEmpty(message = "Vui lòng chọn ít nhất 1 sản phẩm")
    List<Long> productIds
) {

}
