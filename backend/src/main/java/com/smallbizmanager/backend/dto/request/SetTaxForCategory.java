package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.constraints.NotEmpty;

public record SetTaxForCategory(
    @NotEmpty(message = "Vui lòng chọn ít nhất 1 nhóm sản phẩm")
    List<Long> categoryIds
) {

}
