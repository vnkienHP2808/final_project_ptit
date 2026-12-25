package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDateTime;

import org.hibernate.annotations.CreationTimestamp;

import com.smallbizmanager.backend.enums.BankTransactionStatus;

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
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// log giao dịch tiền vào từ webhook SePay
@Entity
@Table(name = "bank_transactions")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class BankTransaction {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    // id giao dịch của SePay — khóa chống retry/trùng xử lý
    @Column(name = "txn_id", length = 100, nullable = false, unique = true)
    @NotBlank(message = "Mã giao dịch không được để trống")
    String txnId;

    // mã tham chiếu ngân hàng
    @Column(name = "reference_code", length = 100)
    String referenceCode;
    
    @Column(name = "account_number", length = 30)
    String accountNumber;

    @Column(name = "amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", inclusive = false, message = "Số tiền phải lớn hơn 0")
    BigDecimal amount;

    @Column(name = "content", columnDefinition = "TEXT")
    String content;

    // mã thanh toán SePay, null nếu không có/không parse được
    @Column(name = "payment_code", length = 50)
    String paymentCode;

    @Column(name = "bank_time")
    LocalDateTime bankTime;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", length = 20, nullable = false)
    @NotNull
    BankTransactionStatus status = BankTransactionStatus.UNMATCHED;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "matched_invoice_id")
    Invoice matchedInvoice;

    @Column(name = "raw_payload", columnDefinition = "TEXT")
    String rawPayload;

    @Column(name = "note", nullable = true)
    String note;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
