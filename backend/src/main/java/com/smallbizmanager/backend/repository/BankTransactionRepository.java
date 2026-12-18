package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.BankTransaction;
import com.smallbizmanager.backend.enums.BankTransactionStatus;

import jakarta.persistence.LockModeType;

public interface BankTransactionRepository extends JpaRepository<BankTransaction, Long>, JpaSpecificationExecutor<BankTransaction> {

    Optional<BankTransaction> findByTxnId(String txnId);

    // chống trùng txn_id an toàn ở DB
    // trả về 1 nếu đã chèn mới, 0 nếu txn_id đã tồn tại.
    @Modifying
    @Query(value = """
            INSERT INTO bank_transactions
                (txn_id, reference_code, account_number, amount, content, bank_time, status, raw_payload)
            VALUES (:txnId, :referenceCode, :accountNumber, :amount, :content, :bankTime, 'UNMATCHED', :rawPayload)
            ON CONFLICT (txn_id) DO NOTHING
            """, nativeQuery = true)
    int insertIfAbsent(
            @Param("txnId") String txnId,
            @Param("referenceCode") String referenceCode,
            @Param("accountNumber") String accountNumber,
            @Param("amount") BigDecimal amount,
            @Param("content") String content,
            @Param("bankTime") LocalDateTime bankTime,
            @Param("rawPayload") String rawPayload);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT bt FROM BankTransaction bt WHERE bt.id = :id")
    Optional<BankTransaction> findByIdForUpdate(@Param("id") Long id);

    // hóa đơn đã có giao dịch MATCHED chưa
    boolean existsByMatchedInvoice_IdAndStatus(Long invoiceId, BankTransactionStatus status);
}
