package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.CustomerGroup;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateCustomerRequest(
    @Size(max = 20, message = "Mã khách hàng tối đa 20 ký tự")
    String code,

    @NotBlank(message = "Tên khách hàng không được để trống")
    @Size(max = 255, message = "Tên khách hàng tối đa 255 ký tự")
    String name,

    @Pattern(
        regexp = "^0\\d{9}$",
        message = "Số điện thoại phải bắt đầu bằng 0 và có đúng 10 chữ số"
    )
    String phone,

    @Email(message = "Email không đúng định dạng")
    @Size(max = 100, message = "Email tối đa 100 ký tự")
    String email,

    @Size(max = 500, message = "Địa chỉ tối đa 500 ký tự")
    String address,

    CustomerGroup customerGroup,

    @DecimalMin(value = "0", message = "Hạn mức công nợ không được âm")
    BigDecimal creditLimit,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {

}
