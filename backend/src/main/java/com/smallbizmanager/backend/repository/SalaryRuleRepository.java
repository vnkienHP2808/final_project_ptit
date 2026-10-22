package com.smallbizmanager.backend.repository;

import java.time.LocalDate;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.SalaryRuleKey;
import com.smallbizmanager.backend.enums.SalaryRuleType;

public interface SalaryRuleRepository extends JpaRepository<SalaryRule, Long> {

    // Các dòng đang có hiệu lực tại 1 ngày; mới nhất đứng trước để snapshot lấy bản mới nhất.
    @Query("""
            SELECT r FROM SalaryRule r
            WHERE r.effectiveFrom <= :date
              AND (r.effectiveTo IS NULL OR r.effectiveTo >= :date)
            ORDER BY r.ruleType ASC, r.ruleKey ASC, r.effectiveFrom DESC
            """)
    List<SalaryRule> findEffectiveAt(@Param("date") LocalDate date);

    List<SalaryRule> findAllByOrderByRuleTypeAscRuleKeyAscEffectiveFromDesc();

    List<SalaryRule> findByRuleTypeAndRuleKeyOrderByEffectiveFromAsc(
            SalaryRuleType ruleType, SalaryRuleKey ruleKey);
}
