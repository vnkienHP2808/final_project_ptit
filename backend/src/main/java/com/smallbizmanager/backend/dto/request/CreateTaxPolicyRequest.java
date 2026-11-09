package com.smallbizmanager.backend.dto.request;

import java.time.LocalDate;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateTaxPolicyRequest(

        @NotBlank(message = "Tên biểu thuế không được để trống")
        @Size(max = 100, message = "Tên biểu thuế tối đa 100 ký tự")
        String name,

        @NotNull(message = "Ngày bắt đầu hiệu lực không được để trống")
        LocalDate effectiveFrom,

        LocalDate effectiveTo,

        @Size(max = 500, message = "Mô tả tối đa 500 ký tự")
        String description,

        @NotEmpty(message = "Biểu thuế phải có ít nhất một bậc")
        @Size(max = 20, message = "Biểu thuế tối đa 20 bậc")
        List<@Valid TaxBracketRequest> brackets
) {
}
