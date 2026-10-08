package com.smallbizmanager.backend.repository;


import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Stocktake;
import com.smallbizmanager.backend.enums.StocktakeStatus;

public interface StocktakeRepository extends JpaRepository<Stocktake, Long> {

    boolean existsByCode(String code);

    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 13) AS INTEGER)) FROM stocktakes WHERE code LIKE :prefix", nativeQuery = true)
    Integer findMaxSequenceForDatePrefix(@Param("prefix") String prefixPattern);

    @EntityGraph(attributePaths = {"warehouse", "createdBy", "approvedBy"})
    @Query(value = """
            SELECT st FROM Stocktake st
            WHERE st.warehouse.id = COALESCE(:warehouseId, st.warehouse.id)
            AND st.status = COALESCE(:status, st.status)
            """,
        countQuery = """
            SELECT COUNT(st) FROM Stocktake st
            WHERE st.warehouse.id = COALESCE(:warehouseId, st.warehouse.id)
            AND st.status = COALESCE(:status, st.status)
                """)
    Page<Stocktake> getListStocktakes(
        @Param("warehouseId") Long warehouseId,
        @Param("status") StocktakeStatus status,
        Pageable pageable);
}
