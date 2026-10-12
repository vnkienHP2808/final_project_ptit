package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Quy tắc tính lương đọc theo kỳ (tỉ lệ bảo hiểm, hệ số OT, phụ cấp,
// giảm trừ gia cảnh, bậc thuế TNCN). Luật đổi thì thêm dòng effective_from mới,
// không sửa dòng cũ để bảng lương cũ còn tra lại được.
@Entity
@Table(name = "salary_rules",
    uniqueConstraints = @UniqueConstraint(name = "uq_salary_rules", columnNames = {"rule_type", "rule_key", "effective_from"}))
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class SalaryRule {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "rule_type", length = 50, nullable = false)
    String ruleType;

    @Column(name = "rule_key", length = 50, nullable = false)
    String ruleKey;

    @Column(name = "rule_value", precision = 15, scale = 2, nullable = false)
    BigDecimal ruleValue;

    @Column(name = "unit", length = 20, nullable = false)
    String unit;

    @Column(name = "effective_from", nullable = false)
    LocalDate effectiveFrom;

    @Column(name = "effective_to")
    LocalDate effectiveTo;

    @Column(name = "description")
    String description;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
