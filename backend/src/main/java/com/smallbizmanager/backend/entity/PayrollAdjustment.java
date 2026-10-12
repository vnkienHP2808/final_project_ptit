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
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Log sửa thủ công dòng lương (ngoại lệ 17.1: bắt buộc nhập lý do) và vết
// phiếu điều chỉnh sau chốt (ngoại lệ 18.1: chốt rồi muốn sửa phải lập phiếu mới,
// ở đây lưu thành các dòng điều chỉnh gắn với kỳ lương).
@Entity
@Table(name = "payroll_adjustments")
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class PayrollAdjustment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "payroll_id", nullable = false)
    Payroll payroll;

    @Column(name = "field_name", length = 50, nullable = false)
    String fieldName;

    @Column(name = "old_value", precision = 15, scale = 2)
    BigDecimal oldValue;

    @Column(name = "new_value", precision = 15, scale = 2)
    BigDecimal newValue;

    @Column(name = "reason", length = 500, nullable = false)
    String reason;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "created_by", nullable = false)
    User createdBy;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
