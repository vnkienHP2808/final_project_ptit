package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.StocktakeItem;

public interface StocktakeItemRepository extends JpaRepository<StocktakeItem, Long>{

    @EntityGraph(attributePaths = {"variant", "variant.product", "variant.product.category"})
    @Query("""
            SELECT i FROM StocktakeItem i
            JOIN i.variant v JOIN v.product p
            WHERE i.stocktake.id = :stocktakeId
              AND (:categoryId IS NULL OR p.category.id = :categoryId)
            """)
    List<StocktakeItem> findByStocktake_Id(
            @Param("stocktakeId") Long stocktakeId,
            @Param("categoryId") Long categoryId);

    boolean existsByStocktake_IdAndActualQuantityIsNotNull(Long stocktakeId);

    List<StocktakeItem> findByStocktake_IdAndActualQuantityIsNotNull(Long stocktakeId);
}
