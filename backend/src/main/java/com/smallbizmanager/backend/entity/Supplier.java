package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import com.smallbizmanager.backend.enums.PaymentTerm;
import com.smallbizmanager.backend.enums.SupplierStatus;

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
@Table(name = "suppliers")
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Supplier {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "code", length = 20, nullable = false, unique = true)
    @NotBlank(message = "Mã nhà cung cấp không được để trống")
    String code;

    @Column(name = "name", length = 255, nullable = false)
    @NotBlank(message = "Tên nhà cung cấp không được để trống")
    String name;

    @Column(name = "tax_code", length = 20, unique = true)
    String taxCode;

    @Column(name = "address", length = 500)
    String address;

    @Column(name = "phone", length = 20)
    String phone;

    @Column(name = "email", length = 100)
    String email;

    @Column(name = "contact_person", length = 255)
    String contactPerson;

    // Điều khoản thanh toán: COD, NET_30, NET_60 — dùng tính due_date phiếu nhập
    @Column(name = "payment_term", length = 20, nullable = false)
    @NotBlank(message = "Điều khoản thanh toán không được để trống")
    PaymentTerm paymentTerm = PaymentTerm.COD;

    @Column(name = "opening_balance", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Công nợ đầu kỳ không được âm")
    BigDecimal openingBalance = BigDecimal.ZERO;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", length = 20, nullable = false)
    @NotNull
    SupplierStatus status = SupplierStatus.ACTIVE;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
