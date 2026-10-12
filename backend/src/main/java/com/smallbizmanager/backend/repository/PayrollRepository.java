package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.Collection;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.enums.PayrollStatus;

public interface PayrollRepository extends JpaRepository<Payroll, Long> {

    // Tổng lương thực nhận của kỳ đã chốt (APPROVED/PAID)
    @Query("""
            SELECT COALESCE(SUM(p.netSalary), 0) FROM Payroll p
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
