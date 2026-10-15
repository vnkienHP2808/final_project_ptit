package com.smallbizmanager.backend.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.BhtnHistory;

public interface BhtnHistoryRepository extends JpaRepository<BhtnHistory, Long> {

    Optional<BhtnHistory> findByEmployeeIdAndPeriod(Long employeeId, String period);

    List<BhtnHistory> findByEmployeeIdOrderByPeriodAsc(Long employeeId);
}
