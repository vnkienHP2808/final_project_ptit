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
import jakarta.persistence.UniqueConstraint;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Lịch sử đóng BHTN ngoài bảng lương (các tháng trước khi dùng hệ thống):
// tính trợ cấp thôi/mất việc phải trừ thời gian đã đóng BHTN (Đ46–Đ47,
// Đ8 NĐ 145/2020). Các tháng trong hệ thống tra trực tiếp từ payrolls.bhtn_amount.
@Entity
@Table(name = "bhtn_history", uniqueConstraints = {
        @UniqueConstraint(name = "uq_bhtn_employee_period", columnNames = {"employee_id", "period"})
})
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class BhtnHistory {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "employee_id", nullable = false)
    Employee employee;

    // Kỳ đóng định dạng yyyy-MM
    @Column(name = "period", length = 7, nullable = false)
    @NotNull
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period;

    // Tiền BHTN người lao động đã đóng trong kỳ (> 0 nghĩa là có tham gia)
    @Column(name = "amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Tiền BHTN không được âm")
    BigDecimal amount = BigDecimal.ZERO;

    @Column(name = "note", length = 500)
    String note;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
