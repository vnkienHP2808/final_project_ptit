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
    uniqueConstraints = @UniqueConstraint(name = "uq_payrolls_employee_period", columnNames = {"employee_id", "period"}))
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

    // Lương chính = lương cơ bản / ngày công chuẩn × công thực tế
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
