package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.CostAllocation;

public interface CostAllocationRepository extends JpaRepository<CostAllocation, Long> {

    List<CostAllocation> findByDepartmentOrderByCostObjectAsc(String department);

    List<CostAllocation> findAllByOrderByDepartmentAscCostObjectAsc();

    // Tổng tỉ lệ đã phân bổ của 1 phòng (không vượt 100%)
    @Query("""
            SELECT COALESCE(SUM(c.percent), 0) FROM CostAllocation c
            WHERE c.department = :department
            """)
    BigDecimal sumPercentByDepartment(@Param("department") String department);
}
