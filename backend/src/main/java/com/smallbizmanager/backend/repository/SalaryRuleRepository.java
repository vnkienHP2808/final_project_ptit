package com.smallbizmanager.backend.repository;

import java.time.LocalDate;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.SalaryRule;

public interface SalaryRuleRepository extends JpaRepository<SalaryRule, Long> {

    // Lấy các rule còn hiệu lực tại ngày chốt kỳ, dòng effective_from mới nhất trước
    @Query("""
            SELECT r FROM SalaryRule r
            WHERE r.ruleType = :type
              AND r.effectiveFrom <= :at
              AND (r.effectiveTo IS NULL OR r.effectiveTo >= :at)
            ORDER BY r.effectiveFrom DESC
            """)
    List<SalaryRule> findEffective(
            @Param("type") String type,
            @Param("at") LocalDate at);
}
