package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.SalaryRule;

public interface SalaryRuleRepository extends JpaRepository<SalaryRule, Long> {

    // Lưu ý: không thêm findEffective theo từng rule_type — PayrollService.loadRules
    // đọc toàn bộ salary_rules 1 lần (findAll) rồi lọc theo kỳ trong bộ nhớ.
}
