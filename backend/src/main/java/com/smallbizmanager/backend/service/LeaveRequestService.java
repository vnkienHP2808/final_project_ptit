package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.Comparator;
import java.util.stream.Collectors;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.SendMailEvent;
import com.smallbizmanager.backend.dto.request.RejectLeaveRequest;
import com.smallbizmanager.backend.dto.request.RequestLeave;
import com.smallbizmanager.backend.dto.response.CreateLeaveRequestResponse;
import com.smallbizmanager.backend.dto.response.CreateLeaveRequestResponse.EmployeeRecord;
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
import com.smallbizmanager.backend.repository.PublicHolidayRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.LeaveRequestRepository;
import com.smallbizmanager.backend.repository.UserRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service 
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Slf4j
public class LeaveRequestService {

    LeaveRequestRepository leaveRequestRepository;
    EmployeeRepository employeeRepository;
    UserRepository userRepository;
    AttendanceRepository attendanceRepository;
    AttendancePeriodRepository attendancePeriodRepository;
    SalaryRuleRepository salaryRuleRepository;
    PublicHolidayRepository publicHolidayRepository;
    PayrollService payrollService;
    ApplicationEventPublisher eventPublisher;

    // tự đăng ký cho mình (nhân viên có tài khoản)
    @Transactional
    public CreateLeaveRequestResponse createSelfLeave(RequestLeave request, Long requesterUserId , Long employeeId){
        if (employeeId == null) {
            throw new AppException("EMPLOYEE_NOT_LINKED", "Tài khoản chưa liên kết hồ sơ nhân viên", HttpStatus.BAD_REQUEST);
        }
        return createForEmployee(request, employeeId, requesterUserId );
    }

    // đăng ký hộ cho nhân viên không có tài khoản
    @Transactional
    public CreateLeaveRequestResponse createOnBehalfLeave(RequestLeave request, Long targetEmployeeId, Long requesterUserId ){
        return createForEmployee(request, targetEmployeeId, requesterUserId );
    }

    private CreateLeaveRequestResponse createForEmployee(RequestLeave request, Long targetEmployeeId, Long requesterUserId ){
        Employee employee = employeeRepository.findByIdAndIsDeletedFalse(targetEmployeeId)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Nhân viên hiện không còn trong hệ thống", HttpStatus.NOT_FOUND));

        if(request.startDate().isAfter(request.endDate())){
            throw new AppException("DAY_CONFLICT", "Ngày bắt đầu không được sau ngày kết thúc", HttpStatus.CONFLICT);
        }
        if (!leaveRequestRepository.findEmployeeOverlapping(targetEmployeeId,
                java.util.List.of(LeaveStatus.PENDING, LeaveStatus.APPROVED),
                request.startDate(), request.endDate()).isEmpty()) {
            throw new AppException("LEAVE_OVERLAPPED",
                    "Đã có đơn nghỉ khác giao với khoảng ngày này, hủy/sửa đơn cũ trước",
                    HttpStatus.CONFLICT);
        }
        // Tháng nào trong đơn đã chốt lương thì chặn ngay từ lúc tạo (duyệt cũng
        // bị chặn nên đơn sẽ kẹt PENDING vĩnh viễn); tháng mới chốt công thì vẫn
        // tạo được, mở khóa rồi duyệt
        requirePayrollEditable(request.startDate(), request.endDate());
        requireWithinEmployment(employee, request.startDate(), request.endDate());

        // Quỹ phép và công nghỉ chỉ tính NGÀY LÀM VIỆC (trừ ngày nghỉ tuần + lễ):
        // đơn trùm cuối tuần/lễ không trừ quỹ oan, không ghi đè công cuối tuần/lễ
        long leaveDays = workingDaysBetween(request.startDate(), request.endDate());

        if (request.leaveType() == LeaveType.ANNUAL && employee.getLeaveBalance().compareTo(BigDecimal.valueOf(leaveDays)) < 0) {
            throw new AppException("DAY_NOT_EOUNGH", "Bạn không còn đủ số ngày nghỉ phép", HttpStatus.BAD_REQUEST);
        }

        User requester = getExistingUser(requesterUserId);

        LeaveRequest leaveRequest = new LeaveRequest();
        leaveRequest.setEmployee(employee);
        leaveRequest.setLeaveType(request.leaveType());
        leaveRequest.setStartDate(request.startDate());
        leaveRequest.setEndDate(request.endDate());
        leaveRequest.setReason(request.reason());
        leaveRequest.setRequestedBy(requester);

        leaveRequestRepository.save(leaveRequest);

        return toCreateLeaveRequestResponse(leaveRequest, employee);
    }

    @Transactional(readOnly = true)
    public Page<CreateLeaveRequestResponse> getListLeaveRequest(LeaveStatus status, Pageable pageable){

        return leaveRequestRepository.searchLeaveRequests(status, pageable)
                .map(leaveRequest -> toCreateLeaveRequestResponse(leaveRequest, leaveRequest.getEmployee()));
    }

    @Transactional(readOnly = true)
    public CreateLeaveRequestResponse getLeaveRequestDetail(Long id){
        LeaveRequest leaveRequest = leaveRequestRepository.findWithEmployeeById(id)
                    .orElseThrow(() -> new AppException("LEAVE_REQUEST_NOT_FOUND", "Không tìm thấy đơn xin nghỉ", HttpStatus.NOT_FOUND));

        return toCreateLeaveRequestResponse(leaveRequest, leaveRequest.getEmployee());
    }

    @Transactional
    public CreateLeaveRequestResponse approveLeave(Long id, Long approverUserId){
        LeaveRequest leaveRequest = leaveRequestRepository.findWithEmployeeById(id)
                    .orElseThrow(() -> new AppException("LEAVE_REQUEST_NOT_FOUND", "Không tìm thấy đơn xin nghỉ", HttpStatus.NOT_FOUND));
        if (leaveRequest.getStatus() != LeaveStatus.PENDING) {
            throw new AppException("LEAVE_REQUEST_ALREADY_PROCESSED", "Đơn đã được xử lý, không thể duyệt lại", HttpStatus.CONFLICT);
        }
        // Nhân viên đã xóa khỏi hệ thống thì không duyệt (đường tạo đã chặn,
        // đường duyệt phải chặn nốt để khỏi ghi công/trừ quỹ cho hồ sơ rác)
        if (leaveRequest.getEmployee() == null
                || Boolean.TRUE.equals(leaveRequest.getEmployee().getIsDeleted())) {
            throw new AppException("EMPLOYEE_NOT_FOUND",
                    "Nhân viên hiện không còn trong hệ thống", HttpStatus.NOT_FOUND);
        }
        // Chặn đơn duyệt sau khi đã có đơn khác giao ngày (2 đơn PENDING cùng đoạn)
        boolean overlapped = leaveRequestRepository.findEmployeeOverlapping(
                leaveRequest.getEmployee().getId(),
                java.util.List.of(LeaveStatus.PENDING, LeaveStatus.APPROVED),
                leaveRequest.getStartDate(), leaveRequest.getEndDate()).stream()
                .anyMatch(other -> !other.getId().equals(leaveRequest.getId()));
        if (overlapped) {
            throw new AppException("LEAVE_OVERLAPPED",
                    "Đã có đơn nghỉ khác giao với khoảng ngày này, hủy/sửa đơn cũ trước",
                    HttpStatus.CONFLICT);
        }
        // Duyệt là ghi công: tháng nào trong đơn đã chốt công thì chặn (kể cả đơn
        // trùm 2 tháng) — tránh chọc thủng khóa chấm công
        requireAttendanceUnlocked(leaveRequest.getStartDate(), leaveRequest.getEndDate());
        requirePayrollEditable(leaveRequest.getStartDate(), leaveRequest.getEndDate());

        Employee employee = leaveRequest.getEmployee();
        requireWithinEmployment(employee, leaveRequest.getStartDate(), leaveRequest.getEndDate());
        long leaveDays = workingDaysBetween(leaveRequest.getStartDate(), leaveRequest.getEndDate());
        if (leaveRequest.getLeaveType() == LeaveType.ANNUAL) {
            if (employee.getLeaveBalance().compareTo(BigDecimal.valueOf(leaveDays)) < 0) {
                throw new AppException("LEAVE_BALANCE_NOT_ENOUGH", "Quỹ phép còn lại không đủ cho đơn này", HttpStatus.CONFLICT);
            }
            employee.setLeaveBalance(employee.getLeaveBalance().subtract(BigDecimal.valueOf(leaveDays)));
        }

        leaveRequest.setStatus(LeaveStatus.APPROVED);
        leaveRequest.setApprovedBy(getExistingUser(approverUserId));
        leaveRequestRepository.save(leaveRequest);

        syncAttendances(employee, leaveRequest, leaveRequest.getStartDate(), leaveRequest.getEndDate());

        sendLeaveMail(employee,
                "Đơn xin nghỉ phép của bạn đã được duyệt",
                "Đơn nghỉ %s từ %s đến %s (%d ngày) đã được phê duyệt."
                        .formatted(leaveTypeName(leaveRequest.getLeaveType()),
                            leaveRequest.getStartDate(),
                            leaveRequest.getEndDate(),
                            leaveDays));

        return toCreateLeaveRequestResponse(leaveRequest, employee);
    }

    // Hủy đơn ĐÃ DUYỆT (duyệt nhầm, đổi kế hoạch): khôi phục quỹ phép + xóa các
    // dòng công đã đồng bộ còn giữ trạng thái LEAVE (dòng đã sửa tay sau duyệt
    // thì giữ). Chặn khi công/kỳ lương liên quan đã chốt.
    @Transactional
    public CreateLeaveRequestResponse cancelLeave(Long id, Long approverUserId){
        LeaveRequest leaveRequest = leaveRequestRepository.findWithEmployeeById(id)
                    .orElseThrow(() -> new AppException("LEAVE_REQUEST_NOT_FOUND", "Không tìm thấy đơn xin nghỉ", HttpStatus.NOT_FOUND));
        if (leaveRequest.getStatus() != LeaveStatus.APPROVED) {
            throw new AppException("LEAVE_REQUEST_ALREADY_PROCESSED", "Chỉ hủy được đơn đã duyệt", HttpStatus.CONFLICT);
        }
        if (leaveRequest.getEmployee() == null
                || Boolean.TRUE.equals(leaveRequest.getEmployee().getIsDeleted())) {
            throw new AppException("EMPLOYEE_NOT_FOUND",
                    "Nhân viên hiện không còn trong hệ thống", HttpStatus.NOT_FOUND);
        }
        requireAttendanceUnlocked(leaveRequest.getStartDate(), leaveRequest.getEndDate());
        requirePayrollEditable(leaveRequest.getStartDate(), leaveRequest.getEndDate());

        Employee employee = leaveRequest.getEmployee();
        if (leaveRequest.getLeaveType() == LeaveType.ANNUAL) {
            long leaveDays = workingDaysBetween(leaveRequest.getStartDate(), leaveRequest.getEndDate());
            employee.setLeaveBalance(employee.getLeaveBalance().add(BigDecimal.valueOf(leaveDays)));
        }
        // Xóa dòng LEAVE do đơn này sinh ra trên toàn đoạn (kể cả cuối tuần/lễ của
        // đơn duyệt trước bản vá chỉ tính ngày làm việc)
        for (LocalDate date = leaveRequest.getStartDate();
                !date.isAfter(leaveRequest.getEndDate()); date = date.plusDays(1)) {
            attendanceRepository.findByEmployeeIdAndWorkDate(employee.getId(), date)
                    .filter(a -> a.getStatus() == AttendanceStatus.LEAVE)
                    .ifPresent(attendanceRepository::delete);
        }

        leaveRequest.setStatus(LeaveStatus.CANCELLED);
        leaveRequestRepository.save(leaveRequest);

        sendLeaveMail(employee,
                "Đơn xin nghỉ phép của bạn đã bị hủy",
                "Đơn nghỉ %s từ %s đến %s đã bị hủy, quỹ phép (nếu có) đã được hoàn lại."
                        .formatted(leaveTypeName(leaveRequest.getLeaveType()),
                            leaveRequest.getStartDate(),
                            leaveRequest.getEndDate()));

        return toCreateLeaveRequestResponse(leaveRequest, employee);
    }

    @Transactional
    public CreateLeaveRequestResponse rejectLeave(Long id, RejectLeaveRequest request, Long approverUserId){
        LeaveRequest leaveRequest = leaveRequestRepository.findWithEmployeeById(id)
                    .orElseThrow(() -> new AppException("LEAVE_REQUEST_NOT_FOUND", "Không tìm thấy đơn xin nghỉ", HttpStatus.NOT_FOUND));
        if (leaveRequest.getStatus() != LeaveStatus.PENDING) {
            throw new AppException("LEAVE_REQUEST_ALREADY_PROCESSED", "Đơn đã được xử lý, không thể từ chối lại", HttpStatus.CONFLICT);
        }

        Employee employee = leaveRequest.getEmployee();
        leaveRequest.setStatus(LeaveStatus.REJECTED);
        leaveRequest.setRejectReason(request.reason().trim());
        leaveRequest.setApprovedBy(getExistingUser(approverUserId));
        leaveRequestRepository.save(leaveRequest);

        sendLeaveMail(employee,
                "Đơn xin nghỉ phép của bạn đã bị từ chối",
                "Đơn nghỉ %s từ %s đến %s đã bị từ chối. Lý do: %s"
                        .formatted(leaveTypeName(leaveRequest.getLeaveType()),
                                leaveRequest.getStartDate(), leaveRequest.getEndDate(),
                                leaveRequest.getRejectReason()));

        return toCreateLeaveRequestResponse(leaveRequest, employee);
    }

    private void syncAttendances(Employee employee, LeaveRequest leaveRequest, LocalDate startDate, LocalDate endDate) {
        // Chỉ phép năm hưởng nguyên lương (ghi đủ công); việc riêng/ốm/thai sản/
        // không lương ghi công 0 (BLLĐ Đ115 chỉ 3 trường hợp việc riêng hưởng lương:
        // kết hôn, con kết hôn, tang — đơn PERSONAL chung không đủ căn cứ hưởng lương)
        // Chỉ ghi ngày làm việc: bỏ qua ngày nghỉ tuần + lễ để không đè công cuối
        // tuần/lễ và không phình công thường (sumMonthly cộng mọi dòng trừ HOLIDAY)
        DayOfWeek restDay = weeklyRestDay();
        java.util.Set<LocalDate> holidays = publicHolidayRepository
                .findByHolidayDateBetween(startDate, endDate).stream()
                .map(PublicHoliday::getHolidayDate)
                .collect(Collectors.toSet());
        BigDecimal paid = leaveRequest.getLeaveType() == LeaveType.ANNUAL ? BigDecimal.ONE
                : BigDecimal.ZERO;
        for (LocalDate date = startDate; !date.isAfter(endDate); date = date.plusDays(1)) {
            if (date.getDayOfWeek() == restDay || holidays.contains(date)) {
                continue;
            }
            LocalDate workDate = date;
            Attendance attendance = attendanceRepository
                    .findByEmployeeIdAndWorkDate(employee.getId(), workDate)
                    .orElseGet(() -> {
                        Attendance fresh = new Attendance();
                        fresh.setEmployee(employee);
                        fresh.setWorkDate(workDate);
                        return fresh;
                    });
            // chỉ đổi status + công, KHÔNG đụng check_in/check_out để giữ bằng chứng chấm tay
            attendance.setStatus(AttendanceStatus.LEAVE);
            attendance.setWorkAmount(paid);
            attendanceRepository.save(attendance);
        }
    }

    // Mọi tháng trong đơn đều phải đang mở khóa chấm công mới được duyệt
    private void requireAttendanceUnlocked(LocalDate start, LocalDate end) {
        if (start == null || end == null) {
            return;
        }
        YearMonth from = YearMonth.from(start);
        YearMonth to = YearMonth.from(end);
        for (YearMonth ym = from; !ym.isAfter(to); ym = ym.plusMonths(1)) {
            boolean locked = attendancePeriodRepository.findById(ym.toString())
                    .map(AttendancePeriod::isFinalized)
                    .orElse(false);
            if (locked) {
                throw new AppException("ATTENDANCE_FINALIZED",
                        "Bảng công tháng %s đã chốt, mở khóa trước khi duyệt đơn".formatted(ym),
                        HttpStatus.CONFLICT);
            }
        }
    }

    // Mọi tháng trong đơn đều phải chưa chốt lương (duyệt/hủy đều đổi công và tiền)
    private void requirePayrollEditable(LocalDate start, LocalDate end) {
        if (start == null || end == null) {
            return;
        }
        YearMonth from = YearMonth.from(start);
        YearMonth to = YearMonth.from(end);
        for (YearMonth ym = from; !ym.isAfter(to); ym = ym.plusMonths(1)) {
            payrollService.requirePeriodEditable(ym.toString());
        }
    }

    // Đơn nghỉ phải nằm trong thời gian làm việc (tránh trừ quỹ cho người đã nghỉ
    // việc hoặc chưa vào làm — công các ngày đó cũng không vào bảng lương)
    private void requireWithinEmployment(Employee employee, LocalDate start, LocalDate end) {
        if (employee == null || start == null || end == null) {
            return;
        }
        if ((employee.getStartDate() != null && employee.getStartDate().isAfter(end))
                || (employee.getEndDate() != null && employee.getEndDate().isBefore(start))) {
            throw new AppException("LEAVE_OUTSIDE_EMPLOYMENT",
                    "Đơn nghỉ nằm ngoài thời gian làm việc của nhân viên",
                    HttpStatus.BAD_REQUEST);
        }
    }

    // Ngày nghỉ hằng tuần do doanh nghiệp chọn (cùng quy tắc CALC.WEEKLY_REST_DAY
    // với chấm công/tính lương; mặc định Chủ nhật — Đ111 BLLĐ)
    DayOfWeek weeklyRestDay() {
        int restValue = salaryRuleRepository.findAll().stream()
                .filter(r -> "CALC".equals(r.getRuleType()) && "WEEKLY_REST_DAY".equals(r.getRuleKey()))
                .max(Comparator.comparing(r -> r.getEffectiveFrom()))
                .map(r -> r.getRuleValue().intValue())
                .orElse(7);
        return (restValue >= 1 && restValue <= 7)
                ? DayOfWeek.of(restValue) : DayOfWeek.SUNDAY;
    }

    // Số ngày làm việc trong đoạn [start, end] (trừ ngày nghỉ tuần + lễ):
    // quỹ phép và công nghỉ chỉ tính trên số này
    long workingDaysBetween(LocalDate start, LocalDate end) {
        if (start == null || end == null || start.isAfter(end)) {
            return 0;
        }
        DayOfWeek restDay = weeklyRestDay();
        java.util.Set<LocalDate> holidays = publicHolidayRepository
                .findByHolidayDateBetween(start, end).stream()
                .map(PublicHoliday::getHolidayDate)
                .collect(Collectors.toSet());
        long days = 0;
        for (LocalDate date = start; !date.isAfter(end); date = date.plusDays(1)) {
            if (date.getDayOfWeek() != restDay && !holidays.contains(date)) {
                days++;
            }
        }
        return days;
    }

    @Transactional(readOnly = true)
    public Page<CreateLeaveRequestResponse> getLeaveRequestsEmployee(Long id, LeaveStatus status, Pageable pageable){
        if (id == null) {
            throw new AppException("EMPLOYEE_NOT_LINKED", "Tài khoản chưa liên kết hồ sơ nhân viên", HttpStatus.BAD_REQUEST);
        }

        return leaveRequestRepository.searchLeaveRequestsEmployee(id, status, pageable)
                .map(leaveRequest -> toCreateLeaveRequestResponse(leaveRequest, leaveRequest.getEmployee()));
    }
    private User getExistingUser(Long userId) {
        return userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));
    }

    private void sendLeaveMail(Employee employee, String subject, String content) {
        if (employee.getEmail() == null || employee.getEmail().isBlank()) {
            return;
        }
        eventPublisher.publishEvent(new SendMailEvent(employee.getEmail(), subject,
                "Xin chào %s,\n%s\n\nTrân trọng!".formatted(employee.getFullName(), content)));
    }

    private String leaveTypeName(LeaveType type) {
        return switch (type) {
            case ANNUAL -> "phép năm";
            case UNPAID -> "không lương";
            case SICK -> "ốm";
            case MATERNITY -> "thai sản";
            case PERSONAL -> "việc riêng";
        };
    }

    private CreateLeaveRequestResponse toCreateLeaveRequestResponse(LeaveRequest leaveRequest, Employee employee){
        User requestedBy = leaveRequest.getRequestedBy();
        return new CreateLeaveRequestResponse(
            leaveRequest.getId(),
            leaveRequest.getLeaveType(),
            leaveRequest.getStartDate(),
            leaveRequest.getEndDate(),
            leaveRequest.getReason(),
            leaveRequest.getStatus(),
            leaveRequest.getCreatedAt(),
            requestedBy != null ? requestedBy.getUsername() : null,
            new EmployeeRecord(
                employee.getId(),
                employee.getCode(),
                employee.getFullName(),
                employee.getGender(),
                employee.getDob(),
                employee.getPhone(),
                employee.getEmail(),
                employee.getDepartment(),
                employee.getPosition()
            )
        );
    }
}
