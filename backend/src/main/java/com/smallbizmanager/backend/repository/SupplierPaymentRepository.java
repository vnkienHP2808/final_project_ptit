package com.smallbizmanager.backend.repository;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.SupplierPayment;

public interface SupplierPaymentRepository extends JpaRepository<SupplierPayment, Long> {

    Page<SupplierPayment> findBySupplier_Id(Long supplierId, Pageable pageable);

    boolean existsByCode(String code);

    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 12) AS INTEGER)) FROM supplier_payments WHERE code LIKE :prefix", nativeQuery = true)
    Integer findMaxCodeNumberForDatePrefix(@Param("prefix") String prefixPattern);
}
