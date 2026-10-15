package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import com.smallbizmanager.backend.enums.CoefficientBase;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.EducationLevel;
import com.smallbizmanager.backend.enums.Gender;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.Region;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "employees")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Employee {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "code", length = 20, nullable = false, unique = true)
    @NotBlank(message = "Mã nhân viên không được để trống")
    String code;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "user_id", unique = true)
    User user;

    @Column(name = "full_name", length = 255, nullable = false)
    @NotBlank(message = "Tên nhân viên không được để trống")
    String fullName;

    @Column(name = "dob")
    LocalDate dob;

    @Enumerated(EnumType.STRING)
    @Column(name = "gender", length = 10)
    Gender gender;

    @Column(name = "id_number", length = 20, unique = true)
    String idNumber;

    @Column(name = "address", length = 500)
    String address;

    @Column(name = "phone", length = 20)
    String phone;

    @Column(name = "email", length = 100)
    String email;

    @Column(name = "department", length = 100)
    String department;

    @Column(name = "position", length = 100)
    String position;

    @Enumerated(EnumType.STRING)
    @Column(name = "contract_type", length = 30, nullable = false)
    @NotNull(message = "Loại hợp đồng không được để trống")
    ContractType contractType;

    // Vùng lương tối thiểu nơi nhân viên làm việc (quyết định trần BHTN + sàn đóng BH)
    @Enumerated(EnumType.STRING)
    @Column(name = "region", length = 20, nullable = false)
    @NotNull(message = "Vùng lương không được để trống")
    Region region = Region.VUNG_I;

    // Cá nhân cư trú (true) hay không cư trú (false) theo Luật Thuế TNCN 2025:
    // không cư trú tính thuế toàn phần 20%, không giảm trừ
    @Column(name = "is_resident", nullable = false)
    @NotNull
    Boolean resident = true;

    // Hình thức trả lương (BLLĐ Đ90): mặc định lương tháng như trước đây
    @Enumerated(EnumType.STRING)
    @Column(name = "pay_basis", length = 20, nullable = false)
    @NotNull(message = "Hình thức trả lương không được để trống")
    PayBasis payBasis = PayBasis.MONTHLY;

    // Đơn giá theo hình thức trả lương (đồng/giờ cho HOURLY, đồng/ngày cho DAILY);
    // MONTHLY không dùng, PIECE lấy từ production_records
    @Column(name = "pay_rate", precision = 15, scale = 2)
    BigDecimal payRate;

    // Lương chính thức của công việc (để đối chiếu lương thử việc tối thiểu 85% — Đ26 BLLĐ);
    // chỉ dùng khi hợp đồng thử việc, các loại khác để trống
    @Column(name = "official_salary", precision = 15, scale = 2)
    BigDecimal officialSalary;

    // Trình độ chuyên môn + có phải quản lý không (đối chiếu thời gian thử việc tối đa — Đ25 BLLĐ)
    @Enumerated(EnumType.STRING)
    @Column(name = "education_level", length = 20)
    EducationLevel educationLevel = EducationLevel.OTHER;

    @Column(name = "is_manager", nullable = false)
    @NotNull
    Boolean manager = false;

    // Ngành, nghề, công việc đặc thù được làm thêm tối đa 300 giờ/năm (thay vì 200)
    @Column(name = "special_ot", nullable = false)
    @NotNull
    Boolean specialOt = false;

    // Hoa hồng doanh thu (% trên doanh số vượt chỉ tiêu) + chỉ tiêu tháng (VND);
    // chỉ dùng khi hình thức trả lương REVENUE
    @Column(name = "commission_rate", precision = 5, scale = 2)
    BigDecimal commissionRate;

    @Column(name = "revenue_target", precision = 15, scale = 2)
    BigDecimal revenueTarget;

    // Phụ cấp phải đóng BHXH của riêng nhân viên (thâm niên, nặng nhọc, khu vực,
    // chức vụ... ghi trong HĐLĐ — QĐ 595): cộng vào căn cứ đóng cùng lương hợp đồng
    @Column(name = "insurable_allowance", precision = 15, scale = 2)
    BigDecimal insurableAllowance;

    // Hệ số lương (VD 2.34) + mốc tính khi trả lương hệ số: lương cơ sở nhà nước
    // hoặc lương tối thiểu vùng — lương tháng = hệ số × mốc
    @Column(name = "salary_coefficient", precision = 8, scale = 3)
    BigDecimal salaryCoefficient;

    @Enumerated(EnumType.STRING)
    @Column(name = "coefficient_base", length = 20)
    CoefficientBase coefficientBase;

    @Column(name = "start_date", nullable = false)
    @NotNull(message = "Ngày vào làm không được để trống")
    LocalDate startDate;

    @Column(name = "end_date")
    LocalDate endDate;

    @Column(name = "base_salary", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Lương cơ bản không được âm")
    BigDecimal baseSalary;

    @Column(name = "insurance_no", length = 30)
    String insuranceNo;

    @Column(name = "insurance_join_date")
    LocalDate insuranceJoinDate;

    @Column(name = "personal_tax_code", length = 20)
    String personalTaxCode;

    @Column(name = "bank_account", length = 50)
    String bankAccount;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "shift_id")
    WorkShift shift;

    @Column(name = "leave_balance", precision = 5, scale = 1, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Quỹ phép không được âm")
    BigDecimal leaveBalance = new BigDecimal("12");

    // Số người phụ thuộc để tính giảm trừ gia cảnh khi tính thuế TNCN
    @Column(name = "dependents", nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Số người phụ thuộc không được âm")
    Integer dependents = 0;

    @Column(name = "is_deleted", nullable = false)
    @NotNull
    Boolean isDeleted = false;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
