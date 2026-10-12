package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.SupplierPaymentAllocation;

public interface SupplierPaymentAllocationRepository extends JpaRepository<SupplierPaymentAllocation, Long> {

    // id các phiếu chi có phân bổ vào phiếu nhập
    @Query("SELECT DISTINCT a.payment.id FROM SupplierPaymentAllocation a WHERE a.payment.id IN :paymentIds")
    List<Long> findPaymentIdsWithAllocations(@Param("paymentIds") List<Long> paymentIds);
}