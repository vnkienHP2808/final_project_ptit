package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import com.smallbizmanager.backend.enums.SalaryRuleKey;
import com.smallbizmanager.backend.enums.SalaryRuleType;
import com.smallbizmanager.backend.enums.SalaryRuleUnit;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// UC19: quy tắc lương có hiệu lực theo thời gian. Key nào không có dòng hiệu lực
// tại ngày tính lương thì PayrollService dùng mặc định ở application.yaml -> payroll.*.
// Nhờ vậy đổi luật/chính sách không cần deploy lại code, vẫn giữ được lịch sử.
@Entity
@Table(
    name = "salary_rules",
    uniqueConstraints = @UniqueConstraint(
            name = "uq_salary_rules",
            columnNames = {"rule_type", "rule_key", "effective_from"})
)
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class SalaryRule {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "rule_type", length = 30, nullable = false)
    @NotNull
    SalaryRuleType ruleType;

    @Enumerated(EnumType.STRING)
    @Column(name = "rule_key", length = 50, nullable = false)
    @NotNull
    SalaryRuleKey ruleKey;

    @Column(name = "rule_value", precision = 15, scale = 4, nullable = false)
    @NotNull
    BigDecimal ruleValue;

    @Enumerated(EnumType.STRING)
    @Column(name = "unit", length = 20, nullable = false)
    @NotNull
    SalaryRuleUnit unit;

    @Column(name = "effective_from", nullable = false)
    @NotNull
    LocalDate effectiveFrom;

    @Column(name = "effective_to")
    LocalDate effectiveTo;

    @Column(name = "description", columnDefinition = "TEXT")
    String description;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
