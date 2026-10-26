package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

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
import jakarta.persistence.UniqueConstraint;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

import com.smallbizmanager.backend.enums.PayrollStatus;

// UC19 rút gọn: 1 dòng = lương tháng 1 nhân viên (lưu snapshot từng khoản để giải trình).
// Lương ngày = base / standard_days; thực nhận = tổng thu nhập - BH - thuế - khấu trừ.
// DRAFT -> APPROVED -> PAID, chốt rồi không sửa.
@Entity
@Table(
    name = "payrolls",
    uniqueConstraints = @UniqueConstraint(name = "uq_payrolls_employee_period", columnNames = {"employee_id", "period"})
)
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Payroll {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "employee_id", nullable = false)
    Employee employee;

    @Column(name = "period", length = 7, nullable = false)
    String period;

    // lương tháng theo HĐLĐ (snapshot)
    @Column(name = "base_salary", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal baseSalary;

    // ngày công chuẩn của tháng (lấy từ attendance_months, mặc định 26)
    @Column(name = "standard_days", nullable = false)
    @NotNull
    Integer standardDays = 26;

    // ngày công thực tế = công PRESENT/HOLIDAY + ngày LEAVE (nghỉ phép tính nguyên ngày)
    @Column(name = "work_days", precision = 5, scale = 1, nullable = false)
    @NotNull
    BigDecimal workDays = BigDecimal.ZERO;

    // lương theo ngày công = base / standard * work_days
    @Column(name = "attendance_salary", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal attendanceSalary = BigDecimal.ZERO;

    // giờ làm thêm BAN NGÀY (ngoài giờ hành chính) lấy từ chấm công; công nhập vào
    // ngày nghỉ hằng tuần được quy đổi 8 giờ/công. Làm thêm ban đêm ngoài phạm vi UC19.
    @Column(name = "ot_hours", precision = 5, scale = 2, nullable = false)
    @NotNull
    BigDecimal otHours = BigDecimal.ZERO;

    // tiền làm thêm giờ = giờ OT x lương giờ x hệ số ngày (150%/200%/300%, Đ.98 BLLĐ
    // 2019); trả đúng mức luật nên được miễn thuế TNCN (Đ.26 NĐ 253/2026/NĐ-CP)
    @Column(name = "ot_amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal otAmount = BigDecimal.ZERO;

    // phụ cấp + khoản bổ sung (ăn ca, xăng xe, điện thoại...), nhập tay trên bảng nháp
    @Column(name = "allowance", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal allowance = BigDecimal.ZERO;

    @Column(name = "bonus_amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal bonus = BigDecimal.ZERO;

    @Column(name = "total_income", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal totalIncome = BigDecimal.ZERO;

    // lương làm căn cứ đóng BH (snapshot) + tiền BH người lao động 10,5%
    @Column(name = "insurance_base", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal insuranceBase = BigDecimal.ZERO;

    @Column(name = "insurance_deduction", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal insuranceDeduction = BigDecimal.ZERO;

    // thu nhập tính thuế + thuế TNCN (lũy tiến 5 bậc, hoặc 10% với thử việc)
    @Column(name = "taxable_income", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal taxableIncome = BigDecimal.ZERO;

    @Column(name = "pit_amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal pitAmount = BigDecimal.ZERO;

    // khấu trừ khác (tối đa 30% lương sau BH + thuế), nhập tay trên bảng nháp
    @Column(name = "other_deduction", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal otherDeduction = BigDecimal.ZERO;

    @Column(name = "net_salary", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal netSalary = BigDecimal.ZERO;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", length = 30, nullable = false)
    @NotNull
    PayrollStatus status = PayrollStatus.DRAFT;

    @Column(name = "paid_at")
    Instant paidAt;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
