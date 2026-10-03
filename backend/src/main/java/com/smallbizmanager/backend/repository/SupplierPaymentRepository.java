package com.smallbizmanager.backend.repository;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.SupplierPayment;

public interface SupplierPaymentRepository extends JpaRepository<SupplierPayment, Long> {

    Page<SupplierPayment> findBySupplier_Id(Long supplierId, Pageable pageable);
}
