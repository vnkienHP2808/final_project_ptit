package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Bonus;

public interface BonusRepository extends JpaRepository<Bonus, Long> {

    List<Bonus> findByEmployeeIdAndPeriodOrderByIdAsc(Long employeeId, String period);

    List<Bonus> findByPeriodOrderById(String period);

    // Tổng thưởng từng người trong kỳ để cộng vào tổng thu nhập
    @Query("""
            SELECT b.employee.id AS employeeId,
                    COALESCE(SUM(b.amount), 0) AS bonusTotal
              FROM Bonus b
              WHERE b.period = :period
              GROUP BY b.employee.id
              """)
    List<BonusTotalRow> sumBonusesByPeriod(@Param("period") String period);

    interface BonusTotalRow {
        Long getEmployeeId();
        BigDecimal getBonusTotal();
    }
}
