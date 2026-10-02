package com.smallbizmanager.backend.repository;

import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.enums.LeaveStatus;

public interface LeaveRequestRepository extends JpaRepository<LeaveRequest, Long>{

    @EntityGraph(attributePaths = {"employee", "requestedBy"})
    Optional<LeaveRequest> findWithEmployeeById(Long id);

    @EntityGraph(attributePaths = {"employee", "requestedBy"})
    @Query("""
            SELECT lr FROM LeaveRequest lr
            WHERE (:status IS NULL OR lr.status = :status)
            """)
    Page<LeaveRequest> searchLeaveRequests(@Param("status") LeaveStatus status, Pageable pageable);

    @EntityGraph(attributePaths = {"employee", "requestedBy"})
    @Query("""
            SELECT lr FROM LeaveRequest lr
            WHERE lr.employee.id = :employeeId 
                AND (:status IS NULL OR lr.status = :status)
            """)
    Page<LeaveRequest> searchLeaveRequestsEmployee(
        @Param("employeeId") Long employeeId,
        @Param("status") LeaveStatus status,
        Pageable pageable);
}
