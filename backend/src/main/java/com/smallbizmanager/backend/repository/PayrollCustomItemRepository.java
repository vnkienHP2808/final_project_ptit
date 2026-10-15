package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.PayrollCustomItem;

public interface PayrollCustomItemRepository extends JpaRepository<PayrollCustomItem, Long> {

    Optional<PayrollCustomItem> findByEmployeeIdAndPeriodAndCode(
            Long employeeId, String period, String code);

    List<PayrollCustomItem> findByEmployeeIdAndPeriodOrderByCodeAsc(Long employeeId, String period);

    // Khoản mẫu còn được kỳ lương nào dùng không (chặn xóa gây lỗi khóa ngoại)
    boolean existsByTemplateItemId(Long templateItemId);

    List<PayrollCustomItem> findByPeriodOrderById(String period);

    // Tổng khoản tùy chỉnh từng người trong kỳ (cả thu nhập + phần đóng BH)
    @Query("""
            SELECT c.employee.id AS employeeId,
                    COALESCE(SUM(c.amount), 0) AS customTotal,
                    COALESCE(SUM(CASE WHEN c.insurable = true THEN c.amount ELSE 0 END), 0)
                        AS insurableTotal
              FROM PayrollCustomItem c
              WHERE c.period = :period
              GROUP BY c.employee.id
              """)
    List<CustomTotalRow> sumCustomByPeriod(@Param("period") String period);

    interface CustomTotalRow {
        Long getEmployeeId();
        BigDecimal getCustomTotal();
        BigDecimal getInsurableTotal();
    }
}
