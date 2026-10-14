package com.smallbizmanager.backend.dto.request;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record UpdateBankAccountRequest(
    @NotBlank(message = "Mã BIN ngân hàng không được để trống")
    @Pattern(regexp = "^\\d{6}$", message = "Mã BIN phải đúng 6 chữ số")
    String bankBin,

    @NotBlank(message = "Số tài khoản không được để trống")
    @Pattern(regexp = "^[0-9]{6,19}$", message = "Số tài khoản phải là 6-19 chữ số")
    String accountNo,

    @NotBlank(message = "Tên chủ tài khoản không được để trống")
    @Size(max = 100, message = "Tên chủ tài khoản tối đa 100 ký tự")
    String accountName
) {
}
