package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.enums.PayrollStatus;

public interface PayrollRepository extends JpaRepository<Payroll, Long> {

    @EntityGraph(attributePaths = {"employee"})
    List<Payroll> findByPeriodOrderById(String period);

    @EntityGraph(attributePaths = {"employee"})
    Optional<Payroll> findWithEmployeeById(Long id);

    Optional<Payroll> findByEmployeeIdAndPeriod(Long employeeId, String period);

    List<Payroll> findByEmployeeIdOrderByPeriodDesc(Long employeeId);

    // Các kỳ có đóng BHTN (để trừ khi tính trợ cấp thôi/mất việc Đ46–Đ47)
    @Query("""
            SELECT p.period FROM Payroll p
            WHERE p.employee.id = :employeeId AND p.bhtnAmount > 0
            """)
    List<String> findBhtnContributedPeriods(@Param("employeeId") Long employeeId);

    boolean existsByPeriodAndStatusIn(String period, Collection<PayrollStatus> statuses);

    long countByPeriodAndStatusIn(String period, Collection<PayrollStatus> statuses);

    // Tổng lương thực nhận của kỳ đã chốt — dashboard UC20 dùng ké 2 query này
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
