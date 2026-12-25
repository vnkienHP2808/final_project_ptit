package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.SupplierPaymentAllocation;

public interface SupplierPaymentAllocationRepository extends JpaRepository<SupplierPaymentAllocation, Long> {
    @Query("""
        select a from SupplierPaymentAllocation a
        join fetch a.purchaseOrder
        where a.payment.id = :paymentId
        order by a.id
        """)
    List<SupplierPaymentAllocation> findByPaymentIdWithPurchaseOrder(@Param("paymentId") Long paymentId);
}