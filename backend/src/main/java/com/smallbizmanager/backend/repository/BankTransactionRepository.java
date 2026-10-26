package com.smallbizmanager.backend.repository;

import java.time.LocalDateTime;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.BankTransaction;
import com.smallbizmanager.backend.enums.BankTransactionStatus;

import jakarta.persistence.LockModeType;

public interface BankTransactionRepository extends JpaRepository<BankTransaction, Long> {

    Optional<BankTransaction> findByTxnId(String txnId);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT bt FROM BankTransaction bt WHERE bt.id = :id")
    Optional<BankTransaction> findByIdForUpdate(@Param("id") Long id);

    // hóa đơn đã có giao dịch MATCHED chưa
    boolean existsByMatchedInvoice_IdAndStatus(Long invoiceId, BankTransactionStatus status);

     @Query(
        value = """
            SELECT bt FROM BankTransaction bt
            WHERE (:status IS NULL OR bt.status = :status)
              AND (:startDate IS NULL OR bt.bankTime >= :startDate)
              AND (:endDate IS NULL OR bt.bankTime < :endDate)
            """,
        countQuery = """
            SELECT COUNT(bt) FROM BankTransaction bt
            WHERE (:status IS NULL OR bt.status = :status)
              AND (:startDate IS NULL OR bt.bankTime >= :startDate)
              AND (:endDate IS NULL OR bt.bankTime < :endDate)
            """
    )
    Page<BankTransaction> getBankTransactionFilter(
        @Param("status") BankTransactionStatus status,
        @Param("startDate") LocalDateTime startDate,
        @Param("endDate") LocalDateTime endDate,
        Pageable pageable
    );
}