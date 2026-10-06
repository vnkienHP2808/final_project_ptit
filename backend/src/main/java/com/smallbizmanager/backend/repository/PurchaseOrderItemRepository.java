package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.PurchaseOrderItem;

public interface PurchaseOrderItemRepository extends JpaRepository<PurchaseOrderItem, Long> {

    @EntityGraph(attributePaths = {"variant"})
    List<PurchaseOrderItem> findByPurchaseOrder_Id(Long purchaseOrderId);
}
