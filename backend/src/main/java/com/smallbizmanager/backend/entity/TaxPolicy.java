package com.smallbizmanager.backend.entity;

import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Biểu thuế TNCN lũy tiến từng phần, có hiệu lực theo khoảng ngày.
// Mỗi policy là một bộ bậc thuế hoàn chỉnh; PayrollService lấy policy đang hiệu lực
// tại ngày cuối kỳ lương để tính, nhờ vậy kỳ cũ vẫn dùng đúng biểu thuế lịch sử.
@Entity
@Table(
    name = "tax_policies",
    uniqueConstraints = @UniqueConstraint(
            name = "uq_tax_policies_from",
            columnNames = {"effective_from"})
)
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class TaxPolicy {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "name", length = 100, nullable = false)
    @NotNull
    String name;

    @Column(name = "effective_from", nullable = false)
    @NotNull
    LocalDate effectiveFrom;

    @Column(name = "effective_to")
    LocalDate effectiveTo;

    @Column(name = "description", columnDefinition = "TEXT")
    String description;

    @OneToMany(mappedBy = "taxPolicy", cascade = CascadeType.ALL, orphanRemoval = true)
    @OrderBy("bracketOrder ASC")
    List<TaxBracket> brackets = new ArrayList<>();

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;

    public void addBracket(TaxBracket bracket) {
        brackets.add(bracket);
        bracket.setTaxPolicy(this);
    }

    public void replaceBrackets(List<TaxBracket> replacements) {
        brackets.clear();
        replacements.forEach(this::addBracket);
    }
}
