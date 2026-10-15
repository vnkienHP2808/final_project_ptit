package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.KpiRecord;

public interface KpiRecordRepository extends JpaRepository<KpiRecord, Long> {

    Optional<KpiRecord> findByEmployeeIdAndPeriod(Long employeeId, String period);

    List<KpiRecord> findByPeriodOrderById(String period);

    // Tổng thưởng KPI từng người trong kỳ để cộng vào tổng thu nhập
    @Query("""
            SELECT k.employee.id AS employeeId,
                    COALESCE(SUM(k.amount), 0) AS kpiTotal
              FROM KpiRecord k
              WHERE k.period = :period
              GROUP BY k.employee.id
              """)
    List<KpiTotalRow> sumKpiByPeriod(@Param("period") String period);

    interface KpiTotalRow {
        Long getEmployeeId();
        BigDecimal getKpiTotal();
    }
}
