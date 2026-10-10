package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "roles")
@Getter 
@Setter 
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Role {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "name", length = 100, nullable = false)
    @NotBlank(message = "Tên vai trò không được để trống")
    String name;

    @Column(name = "code", length = 50, nullable = false, unique = true)
    @NotBlank(message = "Mã code không được để trống")
    String code;

    @Column(name = "description", length = 500, nullable = true)
    String description;

    // Giới hạn chiết khấu % tối đa cho nhân viên có vai trò, null = không giới hạn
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
