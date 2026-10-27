package com.smallbizmanager.backend.repository;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.BankTransaction;
import com.smallbizmanager.backend.enums.BankTransactionStatus;

import jakarta.persistence.LockModeType;

public interface BankTransactionRepository extends JpaRepository<BankTransaction, Long>, JpaSpecificationExecutor<BankTransaction> {

    Optional<BankTransaction> findByTxnId(String txnId);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT bt FROM BankTransaction bt WHERE bt.id = :id")
    Optional<BankTransaction> findByIdForUpdate(@Param("id") Long id);

    // hóa đơn đã có giao dịch MATCHED chưa
    boolean existsByMatchedInvoice_IdAndStatus(Long invoiceId, BankTransactionStatus status);
}
