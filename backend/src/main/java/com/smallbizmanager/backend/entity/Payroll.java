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
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "payrolls")
// CONTRACT với UC "Tính lương" (triển khai sau, hiện chưa có code tính/chốt lương):
// - period: kỳ lương định dạng yyyy-MM (VD "2026-10"), khớp YearMonth.toString()
// - net_salary: lương thực nhận = tổng thu nhập − bảo hiểm − thuế TNCN (bước 11-15 của UC lương)
// - status: dashboard chỉ tính DRAFT/PENDING_APPROVAL ngoài; APPROVED/PAID là số đã chốt
// Dashboard KHÔNG tự tính lương, chỉ tiêu thụ bảng này; khi UC lương ghi số chốt,
// widget lương + profit tự dùng số thật, cờ estimated tự chuyển false.
// TODO(uc-tinh-luong): entity mapping sẵn bảng payrolls để dashboard đọc.
// Người triển khai UC Tính lương chỉ cần ghi đúng contract trên, không cần sửa dashboard.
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

    @Column(name = "base_salary", precision = 15, scale = 2, nullable = false)
    BigDecimal baseSalary;

    @Column(name = "attendance_salary", precision = 15, scale = 2, nullable = false)
    BigDecimal attendanceSalary = BigDecimal.ZERO;

    @Column(name = "ot_amount", precision = 15, scale = 2, nullable = false)
    BigDecimal otAmount = BigDecimal.ZERO;

    @Column(name = "allowance", precision = 15, scale = 2, nullable = false)
    BigDecimal allowance = BigDecimal.ZERO;

    @Column(name = "insurance_deduction", precision = 15, scale = 2, nullable = false)
    BigDecimal insuranceDeduction = BigDecimal.ZERO;

    @Column(name = "other_deduction", precision = 15, scale = 2, nullable = false)
    BigDecimal otherDeduction = BigDecimal.ZERO;

    @Column(name = "net_salary", precision = 15, scale = 2, nullable = false)
    BigDecimal netSalary;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", length = 30, nullable = false)
    PayrollStatus status;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
