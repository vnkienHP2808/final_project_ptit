package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Tạm ứng lương trong kỳ (ứng Nợ 141/Có 111-112, quyết toán trừ Nợ 334/Có 141):
// tính lương tự trừ vào thực nhận, không tính thuế/BH trên khoản ứng.
@Entity
@Table(name = "employee_advances")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class EmployeeAdvance {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "employee_id", nullable = false)
    Employee employee;

    // Kỳ ứng định dạng yyyy-MM, quyết toán cùng kỳ lương
    @Column(name = "period", length = 7, nullable = false)
    @NotNull
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period;

    @Column(name = "amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Tiền tạm ứng không được âm")
    BigDecimal amount = BigDecimal.ZERO;

    @Column(name = "note", length = 500)
    String note;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
