package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.enums.PayrollStatus;

public interface PayrollRepository extends JpaRepository<Payroll, Long> {

    List<Payroll> findByPeriodOrderByIdAsc(String period);

    Optional<Payroll> findByEmployeeIdAndPeriod(Long employeeId, String period);

    boolean existsByPeriodAndStatusIn(String period, List<PayrollStatus> statuses);

    // Tổng lương thực nhận của kỳ đã chốt (APPROVED/PAID) cho dashboard.
    // Không dùng COALESCE trong JPQL; service tự đổi null thành 0.
    @Query("""
            SELECT SUM(p.netSalary) FROM Payroll p
            WHERE p.period = :period AND p.status IN :statuses
            """)
    BigDecimal sumNetSalary(
            @Param("period") String period,
            @Param("statuses") Collection<PayrollStatus> statuses);

    @Query("""
            SELECT COUNT(DISTINCT p.employee.id) FROM Payroll p
            WHERE p.period = :period AND p.status IN :statuses
            """)
    long countPayrolled(
            @Param("period") String period,
            @Param("statuses") Collection<PayrollStatus> statuses);
}
