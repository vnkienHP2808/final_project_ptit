package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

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
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Một bậc trong biểu thuế TNCN. upperBound = null ở bậc cuối cùng (không giới hạn).
@Entity
@Table(
    name = "tax_brackets",
    uniqueConstraints = @UniqueConstraint(
            name = "uq_tax_brackets_policy_order",
            columnNames = {"tax_policy_id", "bracket_order"})
)
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class TaxBracket {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "tax_policy_id", nullable = false)
    @NotNull
    TaxPolicy taxPolicy;

    @Column(name = "bracket_order", nullable = false)
    @NotNull
    Integer bracketOrder;

    @Column(name = "lower_bound", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal lowerBound;

    @Column(name = "upper_bound", precision = 15, scale = 2)
    BigDecimal upperBound;

    @Column(name = "rate", precision = 6, scale = 4, nullable = false)
    @NotNull
    BigDecimal rate;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
