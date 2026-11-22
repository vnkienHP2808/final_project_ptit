package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.LeaveRequestRepository;
import com.smallbizmanager.backend.repository.UserRepository;

/** Duyệt đơn nghỉ ghi chấm công, nên không được duyệt đơn rơi vào tháng đã có bảng lương duyệt/chốt. */
@ExtendWith(MockitoExtension.class)
class LeaveRequestServiceTest {

    @Mock LeaveRequestRepository leaveRequestRepository;
    @Mock EmployeeRepository employeeRepository;
    @Mock UserRepository userRepository;
    @Mock AttendanceRepository attendanceRepository;
    @Mock AttendanceCalendarService attendanceCalendarService;
    @Mock ApplicationEventPublisher eventPublisher;
    @Mock PayrollLockChecker payrollLockChecker;

    LeaveRequestService service;
    Employee employee;
    LeaveRequest leave;

    @BeforeEach
    void setUp() {
        service = new LeaveRequestService(leaveRequestRepository, employeeRepository, userRepository,
                attendanceRepository, attendanceCalendarService, eventPublisher, payrollLockChecker);
        employee = new Employee();
        employee.setId(4L);
        employee.setLeaveBalance(new BigDecimal("12"));
        leave = new LeaveRequest();
        leave.setId(7L);
        leave.setEmployee(employee);
        leave.setLeaveType(LeaveType.ANNUAL);
        leave.setStatus(LeaveStatus.PENDING);
        when(leaveRequestRepository.findWithEmployeeById(7L)).thenReturn(Optional.of(leave));
        lenient().when(attendanceCalendarService.workingDaysBetween(any(), any())).thenReturn(2L);
        lenient().when(attendanceCalendarService.isWorkingDay(any())).thenReturn(true);
        lenient().when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        lenient().when(userRepository.findById(1L)).thenReturn(Optional.of(new User()));
    }

    void dates(String start, String end) {
        leave.setStartDate(LocalDate.parse(start));
        leave.setEndDate(LocalDate.parse(end));
    }

    void assertNothingChanged() {
        assertEquals(LeaveStatus.PENDING, leave.getStatus());
        assertEquals(new BigDecimal("12"), employee.getLeaveBalance());
        verify(attendanceRepository, never()).save(any(Attendance.class));
        verify(leaveRequestRepository, never()).save(any());
    }

    @Test
    void aLeaveInALockedMonthIsRefusedAndNothingChanges() {
        dates("2026-10-12", "2026-10-13");
        when(payrollLockChecker.isLocked("2026-10")).thenReturn(true);

        AppException ex = assertThrows(AppException.class, () -> service.approveLeave(7L, 1L));

        assertEquals("PAYROLL_LOCKED", ex.getCode());
        assertEquals(HttpStatus.CONFLICT, ex.getStatus());
        assertTrue(ex.getMessage().contains("2026-10"));
        assertNothingChanged();
    }

    @Test
    void aLeaveCrossingIntoALockedMonthIsRefused() {
        dates("2026-09-30", "2026-10-01");
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(false);
        when(payrollLockChecker.isLocked("2026-10")).thenReturn(true);

        AppException ex = assertThrows(AppException.class, () -> service.approveLeave(7L, 1L));

        assertEquals("PAYROLL_LOCKED", ex.getCode());
        assertNothingChanged();
    }

    @Test
    void aLeaveInOpenMonthsIsApprovedAndWritesAttendance() {
        dates("2026-11-30", "2026-12-01");

        service.approveLeave(7L, 1L);

        verify(payrollLockChecker).isLocked("2026-11");
        verify(payrollLockChecker).isLocked("2026-12");
        assertEquals(LeaveStatus.APPROVED, leave.getStatus());
        assertEquals(new BigDecimal("10"), employee.getLeaveBalance());
        verify(attendanceRepository, times(2)).save(any(Attendance.class));
    }
}
