package com.smallbizmanager.backend.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.enums.PayrollStatus;

public interface PayrollRepository extends JpaRepository<Payroll, Long> {

    List<Payroll> findByPeriodOrderByIdAsc(String period);

    Optional<Payroll> findByEmployeeIdAndPeriod(Long employeeId, String period);

    boolean existsByPeriodAndStatusIn(String period, List<PayrollStatus> statuses);
}
