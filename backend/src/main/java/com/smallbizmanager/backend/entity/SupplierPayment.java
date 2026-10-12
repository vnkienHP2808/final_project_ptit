package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

import org.hibernate.annotations.CreationTimestamp;

import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.enums.SupplierPaymentKind;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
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
@Table(name = "supplier_payments")
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class SupplierPayment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "code", length = 30, nullable = false, unique = true)
    @NotBlank(message = "Mã phiếu chi không được để trống")
    String code;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "supplier_id", nullable = false)
    Supplier supplier;

    @Column(name = "amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", inclusive = false, message = "Số tiền trả phải lớn hơn 0")
    BigDecimal amount;

    @Enumerated(EnumType.STRING)
    @Column(name = "payment_method", length = 20, nullable = false)
    @NotNull(message = "Hình thức thanh toán không được để trống")
    PaymentMethod paymentMethod;

    @Column(name = "payment_date", nullable = false)
    @NotNull(message = "Ngày trả không được để trống")
    LocalDate paymentDate;

    @Column(name = "note", length = 500)
    String note;

    // ORDER: trả nợ phiếu nhập / OPENING: trả nợ dư đầu kỳ
    @Enumerated(EnumType.STRING)
    @Column(name = "kind", length = 20, nullable = false)
    @NotNull(message = "Loại phiếu chi không được để trống")
    SupplierPaymentKind kind;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "created_by", nullable = false)
    User createdBy;
}
