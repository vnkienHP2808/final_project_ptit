package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateUserRequest(

    @NotBlank(message = "Tên người dùng không được để trống")
    String fullname,

    @NotBlank(message = "Tên tài khoản không được để trống")
    String username,

    @NotBlank(message = "Mật khẩu mới không được để trống")
    @Size(min = 6, message = "Mật khẩu mới phải có ít nhất 6 ký tự")
    String password,

    @Email(message = "Email không đúng định dạng")
    @NotBlank(message = "Email không được để trống")
    String email,

    @Pattern(
        regexp = "^0\\d{9}$",
        message = "Số điện thoại phải bắt đầu bằng 0 và có đúng 10 chữ số"
    )
    String phone,

    @NotEmpty(message = "Vai trò không được để trống")
    List<String> roles,

    // link tài khoản mới với nv có sẵn (optional)
    Long employeeId
) {

}
