package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import com.smallbizmanager.backend.enums.CustomerGroup;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "customer_group_policies", uniqueConstraints = @UniqueConstraint(name = "uk_cgp_group", columnNames = "customer_group"))
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class CustomerGroupPolicy {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "customer_group", length = 30, nullable = false, unique = true)
    @NotNull
    CustomerGroup customerGroup;

    @Column(name = "default_discount_rate", precision = 5, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Chiết khấu mặc định % không được âm")
    @DecimalMax(value = "100", message = "Chiết khấu mặc định % tối đa 100%")
    BigDecimal defaultDiscountRate = BigDecimal.ZERO;

    @Column(name = "default_discount_amount", precision = 15, scale = 2)
    @DecimalMin(value = "0", message = "Chiết khấu mặc định tiền không được âm")
    BigDecimal defaultDiscountAmount;

    // giới hạn, null = không giới hạn thêm
    @Column(name = "max_discount_rate", precision = 5, scale = 2)
    @DecimalMin(value = "0", message = "Chiết khấu tối đa không được âm")
    @DecimalMax(value = "100", message = "Chiết khấu tối đa 100%")
    BigDecimal maxDiscountRate;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}