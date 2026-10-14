package com.smallbizmanager.backend.dto.request;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record RejectStocktakeRequest(
    @NotBlank(message = "Lý do từ chối không được để trống")
    @Size(max = 500, message = "Lý do không quá 500 ký tự")
    String reason
) {

}
