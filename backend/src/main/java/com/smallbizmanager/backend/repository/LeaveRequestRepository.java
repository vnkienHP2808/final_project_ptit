package com.smallbizmanager.backend.repository;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;

public interface LeaveRequestRepository extends JpaRepository<LeaveRequest, Long>{

    // Đơn đã duyệt giao với tháng lương — đếm ngày nghỉ không lương (ngoại lệ 13.1)
    @Query("""
            SELECT lr FROM LeaveRequest lr
            WHERE lr.status = :status
              AND lr.leaveType = :type
              AND lr.startDate <= :to
              AND lr.endDate >= :from
            """)
    List<LeaveRequest> findApprovedOverlapping(
            @Param("status") LeaveStatus status,
            @Param("type") LeaveType type,
            @Param("from") LocalDate from,
            @Param("to") LocalDate to);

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
