package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.EmployeeAdvance;

public interface EmployeeAdvanceRepository extends JpaRepository<EmployeeAdvance, Long> {

    List<EmployeeAdvance> findByEmployeeIdAndPeriodOrderByIdAsc(Long employeeId, String period);

    List<EmployeeAdvance> findByPeriodOrderById(String period);

    // Tổng tạm ứng từng người trong kỳ để trừ vào thực nhận
    @Query("""
            SELECT a.employee.id AS employeeId,
                    COALESCE(SUM(a.amount), 0) AS advanceTotal
              FROM EmployeeAdvance a
              WHERE a.period = :period
              GROUP BY a.employee.id
              """)
    List<AdvanceTotalRow> sumAdvancesByPeriod(@Param("period") String period);

    interface AdvanceTotalRow {
        Long getEmployeeId();
        BigDecimal getAdvanceTotal();
    }
}
