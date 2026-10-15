package com.smallbizmanager.backend.dto.request;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.CoefficientBase;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.EducationLevel;
import com.smallbizmanager.backend.enums.Gender;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.Region;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record UpdateEmployeeRequest(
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

    LocalDate startDate,

    LocalDate endDate,

    ContractType contractType,

    // null = giữ nguyên vùng hiện tại
    Region region,

    // null = giữ nguyên (cư trú/không cư trú) hiện tại
    Boolean resident,

    // null = giữ nguyên hình thức trả lương hiện tại
    PayBasis payBasis,

    // null = giữ nguyên đơn giá hiện tại
    @DecimalMin(value = "0", message = "Đơn giá không được âm")
    BigDecimal payRate,

    // null = giữ nguyên lương chính thức hiện tại
    @DecimalMin(value = "0", message = "Lương chính thức không được âm")
    BigDecimal officialSalary,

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
    Integer dependents,

    // null = giữ nguyên; <= 0 = gỡ ca về mặc định; > 0 = gán ca
    Long shiftId,

    // null = giữ nguyên trình độ / cờ quản lý / đặc thù / hoa hồng / chỉ tiêu
    EducationLevel educationLevel,

    Boolean manager,

    Boolean specialOt,

    @DecimalMin(value = "0", message = "Tỉ lệ hoa hồng không được âm")
    BigDecimal commissionRate,

    @DecimalMin(value = "0", message = "Chỉ tiêu doanh thu không được âm")
    BigDecimal revenueTarget,

    // null = giữ nguyên phụ cấp đóng BHXH
    @DecimalMin(value = "0", message = "Phụ cấp đóng bảo hiểm không được âm")
    BigDecimal insurableAllowance,

    // null = giữ nguyên hệ số / mốc tính lương hệ số
    @DecimalMin(value = "0", message = "Hệ số lương không được âm")
    BigDecimal salaryCoefficient,

    CoefficientBase coefficientBase
) {

}
