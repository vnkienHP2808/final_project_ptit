package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

import org.hibernate.annotations.CreationTimestamp;

import com.smallbizmanager.backend.enums.SeveranceType;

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
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Lần chi trợ cấp thôi/mất việc: lần tính sau phải trừ thời gian đã hưởng
// (Đ46–Đ47 BLLĐ). Ghi số tháng thâm niên đã được tính để trừ tự động.
@Entity
@Table(name = "severance_payments")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class SeverancePayment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "employee_id", nullable = false)
    Employee employee;

    @Enumerated(EnumType.STRING)
    @Column(name = "benefit_type", length = 20, nullable = false)
    @NotNull
    SeveranceType benefitType = SeveranceType.SEVERANCE;

    // Ngày chi trả
    @Column(name = "paid_date", nullable = false)
    @NotNull(message = "Ngày chi không được để trống")
    LocalDate paidDate;

    // Số tháng thâm niên đã được tính trong lần chi này (để trừ lần sau)
    @Column(name = "covered_months", nullable = false)
    @NotNull
    @Min(value = 0, message = "Số tháng đã tính không được âm")
    Integer coveredMonths = 0;

    @Column(name = "amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Tiền trợ cấp không được âm")
    BigDecimal amount = BigDecimal.ZERO;

    @Column(name = "note", length = 500)
    String note;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
