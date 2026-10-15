package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

import org.hibernate.annotations.CreationTimestamp;

import com.smallbizmanager.backend.enums.PaymentMethod;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// Phiếu chi trả lương (tiền mặt/chuyển khoản, chi 1 lần hoặc nhiều lần trong kỳ):
// theo dõi công nợ 334 phải trả — đã trả — còn lại cùng kỳ lương
@Entity
@Table(name = "payment_vouchers")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class PaymentVoucher {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "period", length = 7, nullable = false)
    @NotNull
    @Pattern(regexp = "^[0-9]{4}-(0[1-9]|1[0-2])$", message = "Kỳ phải có định dạng yyyy-MM")
    String period;

    @Column(name = "amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", inclusive = false, message = "Số tiền chi phải lớn hơn 0")
    BigDecimal amount;

    @Enumerated(EnumType.STRING)
    @Column(name = "method", length = 20, nullable = false)
    @NotNull
    PaymentMethod method = PaymentMethod.BANK_TRANSFER;

    // Ngày chi thực tế (mặc định hôm nay)
    @Column(name = "paid_date", nullable = false)
    LocalDate paidDate = LocalDate.now();

    @Column(name = "note", length = 500)
    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
