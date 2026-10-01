package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.LeaveRequest;

public interface LeaveRequestRepository extends JpaRepository<LeaveRequest, Long>{

}
