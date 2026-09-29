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
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "customers")
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    // KH-00001, hệ thống tự sinh
    @Column(name = "code", length = 20, nullable = false, unique = true)
    @NotBlank(message = "Mã khách hàng không được để trống")
    String code;

    @Column(name = "name", length = 255, nullable = false)
    @NotBlank(message = "Tên khách hàng không được để trống")
    String name;

    @Column(name = "phone", length = 20, unique = true)
    String phone;

    @Column(name = "email", length = 100)
    String email;


    @Column(name = "address", length = 500)
    String address;

    // RETAIL (lẻ), WHOLESALE (sỉ), VIP — áp chính sách giá khác nhau
    @Enumerated(EnumType.STRING)
    @Column(name = "customer_group", length = 30, nullable = false)
    @NotNull
    CustomerGroup customerGroup = CustomerGroup.RETAIL;

    // Hạn mức công nợ, chỉ áp dụng khách sỉ; NULL nghĩa là không giới hạn
    @Column(name = "credit_limit", precision = 15, scale = 2)
    @DecimalMin(value = "0", message = "Hạn mức công nợ không được âm")
    BigDecimal creditLimit;

    @Column(name = "point", nullable = false)
    @NotNull
    Integer point = 0;

    @Column(name = "note", length = 500)
    String note;

    @Column(name = "is_deleted", nullable = false)
    @NotNull
    Boolean isDeleted = false;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
