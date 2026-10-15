package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;

import com.smallbizmanager.backend.enums.PayrollStatus;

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
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Dòng lương của 1 nhân viên trong 1 kỳ (period yyyy-MM).
// CONTRACT với dashboard UC20: period đúng định dạng yyyy-MM, net_salary là lương
// thực nhận (tổng thu nhập − bảo hiểm − thuế), APPROVED/PAID là số đã chốt.
@Entity
@Table(name = "payrolls",
    uniqueConstraints = @UniqueConstraint(name = "uq_payrolls_employee_period_run", columnNames = {"employee_id", "period", "run_type"}))
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Payroll {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "employee_id", nullable = false)
    Employee employee;

    // Kỳ lương định dạng yyyy-MM
    @Column(name = "period", length = 7, nullable = false)
    String period;

    // Lượt tính trong kỳ: tạm ứng (ứng trước, không BH/thuế) hay chính thức
    @Enumerated(EnumType.STRING)
    @Column(name = "run_type", length = 20, nullable = false)
    com.smallbizmanager.backend.enums.RunType runType =
            com.smallbizmanager.backend.enums.RunType.OFFICIAL;

    @Column(name = "base_salary", precision = 15, scale = 2, nullable = false)
    BigDecimal baseSalary;

    // Lương chính = lương cơ bản / ngày công chuẩn × công thực tế
    @Column(name = "attendance_salary", precision = 15, scale = 2, nullable = false)
    BigDecimal attendanceSalary = BigDecimal.ZERO;

    @Column(name = "ot_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal otAmount = BigDecimal.ZERO;

    // Lương làm ngày lễ, Tết = lương ngày × công lễ × hệ số + lương giờ × giờ OT lễ × hệ số
    @Column(name = "holiday_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal holidayAmount = BigDecimal.ZERO;

    // Lương làm ngày nghỉ hằng tuần (Chủ nhật) = lương ngày × công × hệ số
    // + lương giờ × giờ OT × hệ số
    @Column(name = "weekend_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal weekendAmount = BigDecimal.ZERO;

    // Phụ trội làm đêm = lương giờ × (giờ đêm × 30% + giờ OT đêm × 20%) (BLLĐ Đ98)
    @Column(name = "night_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal nightAmount = BigDecimal.ZERO;

    // Lương ngừng việc do nguyên nhân khách quan (Đ99 BLLĐ): dưới 14 ngày trả 100%
    // lương hợp đồng, từ ngày 15 trả không thấp hơn tối thiểu vùng
    @Column(name = "stoppage_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal stoppageAmount = BigDecimal.ZERO;

    // Thưởng kỳ (tháng 13, lễ/Tết, hiệu quả...): cộng vào tổng thu nhập chịu thuế,
    // không tính vào căn cứ đóng BHXH
    @Column(name = "bonus_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal bonusAmount = BigDecimal.ZERO;

    // Tạm ứng kỳ đã trừ vào thực nhận (ứng Nợ 141/Có 111-112, quyết toán Nợ 334/Có 141)
    @Column(name = "advance_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal advanceAmount = BigDecimal.ZERO;

    // % hoàn thành hợp đồng khoán trong kỳ (lương khoán = mức khoán × %)
    @Column(name = "contract_completion", precision = 5, scale = 2, nullable = false)
    BigDecimal contractCompletion = new BigDecimal("100");

    @Column(name = "allowance", precision = 15, scale = 2, nullable = false)
    BigDecimal allowance = BigDecimal.ZERO;

    @Column(name = "insurance_deduction", precision = 15, scale = 2, nullable = false)
    BigDecimal insuranceDeduction = BigDecimal.ZERO;

    // Trong đó: BHTN người lao động đóng trong kỳ (để tra lịch sử đóng
    // khi tính trợ cấp thôi/mất việc Đ46–Đ47: tháng nào đóng BHTN thì trừ ra)
    @Column(name = "bhtn_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal bhtnAmount = BigDecimal.ZERO;

    // Thưởng KPI theo điểm đánh giá hiệu suất: cộng vào thu nhập chịu thuế,
    // không tính vào căn cứ đóng BHXH (như thưởng kỳ)
    @Column(name = "kpi_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal kpiAmount = BigDecimal.ZERO;

    // Khoản lương tùy chỉnh từ mẫu bảng lương (phụ cấp/thưởng thêm theo mẫu):
    // cộng vào thu nhập chịu thuế
    @Column(name = "custom_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal customAmount = BigDecimal.ZERO;

    // Trong đó phần phải đóng BHXH (khoản tùy chỉnh có cờ insurable — QĐ 595)
    @Column(name = "custom_insurable", precision = 15, scale = 2, nullable = false)
    BigDecimal customInsurable = BigDecimal.ZERO;

    // BHXH/BHYT/BHTN người sử dụng lao động đóng trong kỳ (trích chi phí 622/641/642,
    // theo dõi công nợ 338 cùng phần người lao động)
    @Column(name = "employer_insurance", precision = 15, scale = 2, nullable = false)
    BigDecimal employerInsurance = BigDecimal.ZERO;

    @Column(name = "other_deduction", precision = 15, scale = 2, nullable = false)
    BigDecimal otherDeduction = BigDecimal.ZERO;

    @Column(name = "net_salary", precision = 15, scale = 2, nullable = false)
    BigDecimal netSalary;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", length = 30, nullable = false)
    PayrollStatus status;

    // Thời điểm chi trả thực tế (PAID); quá kỳ hạn trả thì tính lãi chậm trả
    @Column(name = "paid_at")
    Instant paidAt;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
