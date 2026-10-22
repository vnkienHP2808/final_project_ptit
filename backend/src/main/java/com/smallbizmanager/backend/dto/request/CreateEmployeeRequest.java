package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.Gender;

import com.fasterxml.jackson.annotation.JsonIgnore;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateEmployeeRequest(

    @NotBlank(message = "Họ tên không được để trống")
    @Size(max = 255, message = "Họ tên tối đa 255 ký tự")
    String fullName,

    LocalDate dob,

    Gender gender,

    @Pattern(
        regexp = "^(\\d{9}|\\d{12})$",
        message = "Số CMND/CCCD phải là 9 hoặc 12 số"
    )
    String idNumber,

    @Size(max = 500, message = "Địa chỉ tối đa 500 ký tự")
    String address,

    @Pattern(
        regexp = "^0\\d{9}$",
        message = "Số điện thoại phải bắt đầu bằng 0 và có đúng 10 chữ số"
    )
    String phone,

    @Email(message = "Email không đúng định dạng")
    @Size(max = 100, message = "Email tối đa 100 ký tự")
    String email,

    @Size(max = 100, message = "Phòng ban tối đa 100 ký tự")
    String department,

    @Size(max = 100, message = "Chức vụ tối đa 100 ký tự")
    String position,

    @NotNull(message = "Ngày vào làm không được để trống")
    LocalDate startDate,

    @NotNull(message = "Loại hợp đồng không được để trống")
    ContractType contractType,

    @NotNull(message = "Lương cơ bản không được để trống")
    @DecimalMin(value = "0", message = "Lương cơ bản không được âm")
    BigDecimal baseSalary,

    @Size(max = 30, message = "Số sổ BHXH tối đa 30 ký tự")
    String insuranceNo,

    LocalDate insuranceJoinDate,

    @Pattern(
        regexp = "^\\d{10}(\\d{3})?$",
        message = "Mã số thuế cá nhân phải là 10 hoặc 13 số"
    )
    String personalTaxCode,

    @Size(max = 50, message = "Số tài khoản tối đa 50 ký tự")
    String bankAccount,

    @Min(value = 0, message = "Số người phụ thuộc không được âm")
    Integer dependentsCount,

    @DecimalMin(value = "0", message = "Lương đóng BHXH không được âm")
    BigDecimal insuranceSalary,

    boolean createAccount,

    List<@NotBlank(message = "Mã vai trò không được để trống") String> roleCodes
) {

    @AssertTrue(message = "Không tạo tài khoản thì vai trò phải để trống")
    @JsonIgnore
    public boolean isRoleCodesEmptyWhenNoAccount() {
        return createAccount || roleCodes == null || roleCodes.isEmpty();
    }
}
