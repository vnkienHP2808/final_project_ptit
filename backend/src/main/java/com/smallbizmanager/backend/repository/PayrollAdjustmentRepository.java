package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.PayrollAdjustment;

public interface PayrollAdjustmentRepository extends JpaRepository<PayrollAdjustment, Long> {

    @EntityGraph(attributePaths = {"createdBy"})
    List<PayrollAdjustment> findByPayrollIdOrderByCreatedAtDesc(Long payrollId);
}
