package com.smallbizmanager.backend.repository;

import com.smallbizmanager.backend.entity.AttendancePeriod;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AttendancePeriodRepository extends JpaRepository<AttendancePeriod, String> {
}
