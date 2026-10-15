package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;

import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.LeaveRequestRepository;
import com.smallbizmanager.backend.repository.UserRepository;

@ExtendWith(MockitoExtension.class)
class LeaveRequestServiceTest {

    @Mock
    LeaveRequestRepository leaveRequestRepository;
    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    UserRepository userRepository;
    @Mock
    AttendanceRepository attendanceRepository;
    @Mock
    ApplicationEventPublisher eventPublisher;

    @InjectMocks
    LeaveRequestService leaveRequestService;

    private Employee employee() {
        Employee e = new Employee();
        e.setId(1L);
        e.setCode("NV-00001");
        e.setFullName("Nguyen Van A");
        e.setStartDate(LocalDate.of(2024, 1, 1));
        e.setLeaveBalance(new BigDecimal("12"));
        return e;
    }

    private LeaveRequest leave(LeaveType type, LocalDate from, LocalDate to) {
        LeaveRequest l = new LeaveRequest();
        l.setId(1L);
        l.setEmployee(employee());
        l.setLeaveType(type);
        l.setStatus(LeaveStatus.PENDING);
        l.setStartDate(from);
        l.setEndDate(to);
        return l;
    }

    @Test
    void approve_AnnualWritesFullWork() {
        // Phép năm hưởng nguyên lương (Đ113): ngày nghỉ ghi đủ 1 công, trừ quỹ phép
        LeaveRequest l = leave(LeaveType.ANNUAL, LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 2));
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        when(userRepository.findById(any())).thenReturn(Optional.of(new User()));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any()))
                .thenReturn(Optional.empty());

        leaveRequestService.approveLeave(1L, 1L);

        ArgumentCaptor<Attendance> cap = ArgumentCaptor.forClass(Attendance.class);
        verify(attendanceRepository, times(2)).save(cap.capture());
        assertThat(cap.getAllValues()).hasSize(2);
        assertThat(cap.getAllValues())
                .allMatch(a -> BigDecimal.ONE.compareTo(a.getWorkAmount()) == 0);
        assertThat(l.getEmployee().getLeaveBalance()).isEqualByComparingTo(new BigDecimal("10"));
    }

    @Test
    void approve_UnpaidWritesZeroWork() {
        LeaveRequest l = leave(LeaveType.UNPAID, LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 1));
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        when(userRepository.findById(any())).thenReturn(Optional.of(new User()));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any()))
                .thenReturn(Optional.empty());

        leaveRequestService.approveLeave(1L, 1L);

        ArgumentCaptor<Attendance> cap = ArgumentCaptor.forClass(Attendance.class);
        verify(attendanceRepository).save(cap.capture());
        assertThat(cap.getValue().getWorkAmount()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(l.getEmployee().getLeaveBalance()).isEqualByComparingTo(new BigDecimal("12"));
    }

    @Test
    void approve_PersonalWritesFullWorkWithoutBalance() {
        // Việc riêng hưởng nguyên lương (Đ115): đủ công, không trừ quỹ phép năm
        LeaveRequest l = leave(LeaveType.PERSONAL, LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 3));
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        when(userRepository.findById(any())).thenReturn(Optional.of(new User()));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any()))
                .thenReturn(Optional.empty());

        leaveRequestService.approveLeave(1L, 1L);

        ArgumentCaptor<Attendance> cap = ArgumentCaptor.forClass(Attendance.class);
        verify(attendanceRepository, times(3)).save(cap.capture());
        assertThat(cap.getAllValues())
                .allMatch(a -> BigDecimal.ONE.compareTo(a.getWorkAmount()) == 0);
        assertThat(l.getEmployee().getLeaveBalance()).isEqualByComparingTo(new BigDecimal("12"));
    }
}
