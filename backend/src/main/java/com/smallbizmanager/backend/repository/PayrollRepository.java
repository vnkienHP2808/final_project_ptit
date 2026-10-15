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
import com.smallbizmanager.backend.enums.RunType;

public interface PayrollRepository extends JpaRepository<Payroll, Long> {

    // Mọi truy vấn theo kỳ/NV đều phải kèm lượt tính (runType): bản không lọc lượt
    // đã xóa để không cộng nhầm tạm ứng vào lương chính thức (dashboard, trợ cấp...)
    @EntityGraph(attributePaths = {"employee"})
    List<Payroll> findByPeriodAndRunTypeOrderById(String period, RunType runType);

    @EntityGraph(attributePaths = {"employee"})
    Optional<Payroll> findWithEmployeeById(Long id);

    Optional<Payroll> findByEmployeeIdAndPeriodAndRunType(
            Long employeeId, String period, RunType runType);

    List<Payroll> findByEmployeeIdOrderByPeriodDesc(Long employeeId);

    // Các kỳ có đóng BHTN (để trừ khi tính trợ cấp thôi/mất việc Đ46–Đ47)
    @Query("""
            SELECT p.period FROM Payroll p
            WHERE p.employee.id = :employeeId AND p.bhtnAmount > 0
            """)
    List<String> findBhtnContributedPeriods(@Param("employeeId") Long employeeId);

    boolean existsByPeriodAndRunTypeAndStatusIn(
            String period, RunType runType, Collection<PayrollStatus> statuses);

    // Tổng lương thực nhận của kỳ đã chốt — chỉ tính lượt chính thức (tạm ứng
    // đã trừ trong thực nhận, không cộng dồn 2 lần) — dashboard UC20 dùng ké
    @Query("""
            SELECT COALESCE(SUM(p.netSalary), 0) FROM Payroll p
            WHERE p.period = :period AND p.status IN :statuses
              AND p.runType = com.smallbizmanager.backend.enums.RunType.OFFICIAL
            """)
    BigDecimal sumNetSalary(
            @Param("period") String period,
            @Param("statuses") Collection<PayrollStatus> statuses);

    @Query("""
            SELECT COUNT(DISTINCT p.employee.id) FROM Payroll p
            WHERE p.period = :period AND p.status IN :statuses
              AND p.runType = com.smallbizmanager.backend.enums.RunType.OFFICIAL
            """)
    long countPayrolled(
            @Param("period") String period,
            @Param("statuses") Collection<PayrollStatus> statuses);
}
