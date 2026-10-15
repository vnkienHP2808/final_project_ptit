package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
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

import com.smallbizmanager.backend.dto.request.RequestLeave;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.AttendancePeriod;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.entity.PublicHoliday;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendancePeriodRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.LeaveRequestRepository;
import com.smallbizmanager.backend.repository.PublicHolidayRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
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
    AttendancePeriodRepository attendancePeriodRepository;
    @Mock
    PayrollService payrollService;
    @Mock
    SalaryRuleRepository salaryRuleRepository;
    @Mock
    PublicHolidayRepository publicHolidayRepository;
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

    private static PublicHoliday holiday(LocalDate date) {
        PublicHoliday h = new PublicHoliday();
        h.setHolidayDate(date);
        h.setName("Lễ");
        return h;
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
        // Việc riêng chung không đủ căn cứ hưởng lương (BLLĐ Đ115 chỉ 3 trường hợp
        // hiếu/hỷ): ghi công 0, không trừ quỹ phép năm
        LeaveRequest l = leave(LeaveType.PERSONAL, LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 3));
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        when(userRepository.findById(any())).thenReturn(Optional.of(new User()));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any()))
                .thenReturn(Optional.empty());

        leaveRequestService.approveLeave(1L, 1L);

        ArgumentCaptor<Attendance> cap = ArgumentCaptor.forClass(Attendance.class);
        verify(attendanceRepository, times(3)).save(cap.capture());
        assertThat(cap.getAllValues())
                .allMatch(a -> BigDecimal.ZERO.compareTo(a.getWorkAmount()) == 0);
        assertThat(l.getEmployee().getLeaveBalance()).isEqualByComparingTo(new BigDecimal("12"));
    }

    @Test
    void approve_AnnualSkipsWeekendAndHoliday() {
        // Phép T7 29/08 – T5 03/09/2026: bỏ CN (nghỉ tuần) + 01–02/09 (lễ),
        // chỉ trừ và ghi công 3 ngày làm việc (29/08, 31/08, 03/09)
        LeaveRequest l = leave(LeaveType.ANNUAL,
                LocalDate.of(2026, 8, 29), LocalDate.of(2026, 9, 3));
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        when(userRepository.findById(any())).thenReturn(Optional.of(new User()));
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of(
                holiday(LocalDate.of(2026, 9, 1)), holiday(LocalDate.of(2026, 9, 2))));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any()))
                .thenReturn(Optional.empty());

        leaveRequestService.approveLeave(1L, 1L);

        ArgumentCaptor<Attendance> cap = ArgumentCaptor.forClass(Attendance.class);
        verify(attendanceRepository, times(3)).save(cap.capture());
        assertThat(cap.getAllValues())
                .allMatch(a -> BigDecimal.ONE.compareTo(a.getWorkAmount()) == 0);
        assertThat(cap.getAllValues())
                .map(a -> a.getWorkDate().getDayOfMonth())
                .containsExactlyInAnyOrder(29, 31, 3);
        assertThat(l.getEmployee().getLeaveBalance()).isEqualByComparingTo(new BigDecimal("9"));
    }

    @Test
    void approve_AnnualOnlySundayDeductsZero() {
        // Phép đúng Chủ nhật (nghỉ tuần): 0 ngày làm việc — không trừ quỹ, không ghi công
        LeaveRequest l = leave(LeaveType.ANNUAL,
                LocalDate.of(2026, 8, 30), LocalDate.of(2026, 8, 30));
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        when(userRepository.findById(any())).thenReturn(Optional.of(new User()));
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());

        leaveRequestService.approveLeave(1L, 1L);

        verify(attendanceRepository, times(0)).save(any());
        assertThat(l.getEmployee().getLeaveBalance()).isEqualByComparingTo(new BigDecimal("12"));
    }

    @Test
    void approve_DeletedEmployeeRejected() {
        // Đơn của NV đã xóa: chặn duyệt (đường tạo đã chặn bằng findByIdAndIsDeletedFalse)
        LeaveRequest l = leave(LeaveType.ANNUAL,
                LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 2));
        l.getEmployee().setIsDeleted(true);
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));

        assertThatThrownBy(() -> leaveRequestService.approveLeave(1L, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("EMPLOYEE_NOT_FOUND"));
    }

    @Test
    void create_OutsideEmploymentRejected() {
        // NV đã nghỉ việc từ 31/08: không tạo đơn nghỉ tháng 09 (trừ quỹ oan)
        Employee emp = employee();
        emp.setEndDate(LocalDate.of(2026, 8, 31));
        when(employeeRepository.findByIdAndIsDeletedFalse(1L)).thenReturn(Optional.of(emp));
        when(leaveRequestRepository.findEmployeeOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());

        assertThatThrownBy(() -> leaveRequestService.createOnBehalfLeave(
                new RequestLeave(LeaveType.ANNUAL,
                        LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 2), "nghi phep"),
                1L, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("LEAVE_OUTSIDE_EMPLOYMENT"));
    }

    @Test
    void create_FinalizedPayrollMonthRejected() {
        // Tháng lương đã chốt: chặn từ lúc tạo (duyệt cũng bị chặn nên đơn sẽ kẹt)
        when(employeeRepository.findByIdAndIsDeletedFalse(1L))
                .thenReturn(Optional.of(employee()));
        when(leaveRequestRepository.findEmployeeOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        doThrow(new AppException("PAYROLL_ALREADY_FINALIZED", "chốt",
                org.springframework.http.HttpStatus.CONFLICT))
                .when(payrollService).requirePeriodEditable("2026-09");

        assertThatThrownBy(() -> leaveRequestService.createOnBehalfLeave(
                new RequestLeave(LeaveType.ANNUAL,
                        LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 2), "nghi phep"),
                1L, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAYROLL_ALREADY_FINALIZED"));
    }

    @Test
    void create_OverlappingRejected() {        // Đã có đơn giao ngày: không cho tạo đơn mới (tránh trừ quỹ 2 lần)
        when(employeeRepository.findByIdAndIsDeletedFalse(1L))
                .thenReturn(Optional.of(employee()));
        LeaveRequest existing = leave(LeaveType.ANNUAL,
                LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 3));
        when(leaveRequestRepository.findEmployeeOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of(existing));

        assertThatThrownBy(() -> leaveRequestService.createOnBehalfLeave(
                new RequestLeave(LeaveType.ANNUAL,
                        LocalDate.of(2026, 9, 2), LocalDate.of(2026, 9, 4), "viec gia dinh"),
                1L, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("LEAVE_OVERLAPPED"));
    }

    @Test
    void approve_OverlappingRejected() {
        // 2 đơn PENDING cùng đoạn: duyệt đơn sau bị chặn khi đã có đơn khác
        LeaveRequest l = leave(LeaveType.ANNUAL,
                LocalDate.of(2026, 9, 2), LocalDate.of(2026, 9, 4));
        LeaveRequest other = leave(LeaveType.PERSONAL,
                LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 3));
        other.setId(2L);
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        when(leaveRequestRepository.findEmployeeOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of(other));

        assertThatThrownBy(() -> leaveRequestService.approveLeave(1L, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("LEAVE_OVERLAPPED"));
    }

    @Test
    void approve_LockedMonthRejected() {
        // Đơn trùm tháng đã chốt công: chặn duyệt để không chọc thủng khóa
        LeaveRequest l = leave(LeaveType.ANNUAL,
                LocalDate.of(2026, 8, 31), LocalDate.of(2026, 9, 3));
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        AttendancePeriod locked =
                new AttendancePeriod();
        locked.setPeriod("2026-09");
        locked.setFinalized(true);
        when(attendancePeriodRepository.findById("2026-08")).thenReturn(Optional.empty());
        when(attendancePeriodRepository.findById("2026-09")).thenReturn(Optional.of(locked));

        assertThatThrownBy(() -> leaveRequestService.approveLeave(1L, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("ATTENDANCE_FINALIZED"));
    }

    @Test
    void cancel_AnnualRestoresBalanceAndDeletesLeaveRows() {
        // Hủy phép năm đã duyệt (T3–T4 01–02/09, quỹ còn 10): hoàn 2 ngày → 12,
        // xóa dòng LEAVE, giữ dòng đã sửa tay sau duyệt
        LeaveRequest l = leave(LeaveType.ANNUAL, LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 2));
        l.setStatus(LeaveStatus.APPROVED);
        l.getEmployee().setLeaveBalance(new BigDecimal("10"));
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        Attendance leaveRow = new Attendance();
        leaveRow.setStatus(AttendanceStatus.LEAVE);
        leaveRow.setWorkAmount(BigDecimal.ONE);
        Attendance editedRow = new Attendance();
        editedRow.setStatus(AttendanceStatus.PRESENT);
        editedRow.setWorkAmount(BigDecimal.ONE);
        when(attendanceRepository.findByEmployeeIdAndWorkDate(1L, LocalDate.of(2026, 9, 1)))
                .thenReturn(Optional.of(leaveRow));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(1L, LocalDate.of(2026, 9, 2)))
                .thenReturn(Optional.of(editedRow));

        var res = leaveRequestService.cancelLeave(1L, 1L);

        assertThat(res.status()).isEqualTo(LeaveStatus.CANCELLED);
        assertThat(l.getEmployee().getLeaveBalance()).isEqualByComparingTo(new BigDecimal("12"));
        verify(attendanceRepository, times(1)).delete(leaveRow);
    }

    @Test
    void cancel_BlockedWhenPayrollFinalized() {
        LeaveRequest l = leave(LeaveType.ANNUAL, LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 2));
        l.setStatus(LeaveStatus.APPROVED);
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));
        doThrow(new AppException("PAYROLL_ALREADY_FINALIZED", "chốt",
                org.springframework.http.HttpStatus.CONFLICT))
                .when(payrollService).requirePeriodEditable("2026-09");

        assertThatThrownBy(() -> leaveRequestService.cancelLeave(1L, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAYROLL_ALREADY_FINALIZED"));
    }

    @Test
    void cancel_DeletedEmployeeRejected() {
        LeaveRequest l = leave(LeaveType.ANNUAL, LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 2));
        l.setStatus(LeaveStatus.APPROVED);
        l.getEmployee().setIsDeleted(true);
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));

        assertThatThrownBy(() -> leaveRequestService.cancelLeave(1L, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("EMPLOYEE_NOT_FOUND"));
    }

    @Test
    void cancel_NonApprovedRejected() {
        LeaveRequest l = leave(LeaveType.ANNUAL, LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 2));
        when(leaveRequestRepository.findWithEmployeeById(1L)).thenReturn(Optional.of(l));

        assertThatThrownBy(() -> leaveRequestService.cancelLeave(1L, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("LEAVE_REQUEST_ALREADY_PROCESSED"));
    }
}
