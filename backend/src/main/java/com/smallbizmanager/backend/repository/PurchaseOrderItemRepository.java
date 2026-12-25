package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.PurchaseOrderItem;

public interface PurchaseOrderItemRepository extends JpaRepository<PurchaseOrderItem, Long> {

    @EntityGraph(attributePaths = {"variant", "variant.product"})
    List<PurchaseOrderItem> findByPurchaseOrder_Id(Long purchaseOrderId);

    @Query(value = "SELECT COUNT(*) > 0 FROM purchase_order_items WHERE tax_category_id = :id", nativeQuery = true)
    boolean existsByTaxCategoryId(@Param("id") Long id);
}
