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
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "tax_categories",
       uniqueConstraints = @UniqueConstraint(
               name = "uq_tax_categories_name_from",
               columnNames = {"name", "effective_from"}))
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class TaxCategory {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    // Một tên có thể có nhiều "phiên bản" (mỗi phiên bản 1 khoảng hiệu lực),
    // chỉ chặn trùng tuyệt đối (tên + ngày bắt đầu hiệu lực).
    @Column(name = "name", length = 100, nullable = false)
    @NotBlank(message = "Tên nhóm thuế không được để trống")
    String name;

    @Column(name = "rate", precision = 5, scale = 2, nullable = false)
    @NotNull(message = "Thuế suất không được để trống")
    @DecimalMin(value = "0", message = "Thuế suất không được âm")
    @DecimalMax(value = "100", message = "Thuế suất tối đa 100%")
    BigDecimal rate;

    @Column(name = "effective_from", nullable = false)
    @NotNull(message = "Ngày bắt đầu hiệu lực không được để trống")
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
