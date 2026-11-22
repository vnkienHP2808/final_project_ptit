package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.temporal.ChronoUnit;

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
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceRepository;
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
    AttendanceCalendarService attendanceCalendarService;
    ApplicationEventPublisher eventPublisher;
    PayrollLockChecker payrollLockChecker;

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

        // quỹ phép trừ theo NGÀY LÀM VIỆC: ngày nghỉ hằng tuần (Đ.111 BLLĐ 2019), ngày lễ
        // (Đ.112) không tính vào ngày nghỉ hằng năm (Đ.113) nên không trừ quỹ
        long leaveDays = attendanceCalendarService.workingDaysBetween(request.startDate(), request.endDate());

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
        // duyệt đơn ghi chấm công, nên mọi tháng đơn đi qua phải chưa có bảng lương duyệt/chốt
        requireNoLockedPayroll(leaveRequest.getStartDate(), leaveRequest.getEndDate());

        Employee employee = leaveRequest.getEmployee();
        // thông báo đếm toàn bộ ngày trong đơn; quỹ phép trừ theo ngày làm việc
        // (ngày nghỉ hằng tuần Đ.111, ngày lễ Đ.112 không tính vào phép năm Đ.113)
        long rangeDays = ChronoUnit.DAYS.between(leaveRequest.getStartDate(), leaveRequest.getEndDate()) + 1;
        long leaveDays = attendanceCalendarService.workingDaysBetween(
                leaveRequest.getStartDate(), leaveRequest.getEndDate());
        if (leaveRequest.getLeaveType() == LeaveType.ANNUAL) {
            if (employee.getLeaveBalance().compareTo(BigDecimal.valueOf(leaveDays)) < 0) {
                throw new AppException("LEAVE_BALANCE_NOT_ENOUGH", "Quỹ phép còn lại không đủ cho đơn này", HttpStatus.CONFLICT);
            }
            employee.setLeaveBalance(employee.getLeaveBalance().subtract(BigDecimal.valueOf(leaveDays)));
        }

        leaveRequest.setStatus(LeaveStatus.APPROVED);
        leaveRequest.setApprovedBy(getExistingUser(approverUserId));
        leaveRequestRepository.save(leaveRequest);

        syncAttendances(leaveRequest);

        sendLeaveMail(employee,
                "Đơn xin nghỉ phép của bạn đã được duyệt",
                "Đơn nghỉ %s từ %s đến %s (%d ngày) đã được phê duyệt."
                        .formatted(leaveTypeName(leaveRequest.getLeaveType()),
                            leaveRequest.getStartDate(),
                            leaveRequest.getEndDate(),
                            rangeDays));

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

    // Đồng bộ chấm công theo đơn nghỉ đã duyệt:
    // - phép năm (ANNUAL): LEAVE — hưởng nguyên lương (Đ.113 BLLĐ 2019); bảng lương
    //   vẫn tính đủ 1 công cho ngày LEAVE.
    // - không lương/ốm/thai sản (UNPAID/SICK/MATERNITY): ABSENT, 0 công — không hưởng
    //   lương (Đ.115 BLLĐ 2019); ốm đau/thai sản hưởng chế độ BHXH riêng, không qua lương.
    // - bỏ qua ngày nghỉ hằng tuần (Đ.111) và ngày lễ (Đ.112): không đi làm cũng không
    //   bị trừ lương nên không cần ghi công.
    // Chỉ đổi status + công, KHÔNG đụng check_in/check_out để giữ bằng chứng chấm tay.
    private void syncAttendances(LeaveRequest leaveRequest) {
        Employee employee = leaveRequest.getEmployee();
        boolean annual = leaveRequest.getLeaveType() == LeaveType.ANNUAL;
        for (LocalDate date = leaveRequest.getStartDate(); !date.isAfter(leaveRequest.getEndDate()); date = date.plusDays(1)) {
            if (!attendanceCalendarService.isWorkingDay(date)) {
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
            attendance.setStatus(annual ? AttendanceStatus.LEAVE : AttendanceStatus.ABSENT);
            attendance.setWorkAmount(BigDecimal.ZERO);
            attendanceRepository.save(attendance);
        }
    }

    @Transactional(readOnly = true)
    public Page<CreateLeaveRequestResponse> getLeaveRequestsEmployee(Long id, LeaveStatus status, Pageable pageable){
        // Tài khoản chưa liên kết hồ sơ nhân viên thì không thể có đơn nghỉ cá nhân,
        // trả về danh sách rỗng thay vì báo lỗi để màn hình không hiện thông báo sai.
        if (id == null) {
            return Page.empty(pageable);
        }

        return leaveRequestRepository.searchLeaveRequestsEmployee(id, status, pageable)
                .map(leaveRequest -> toCreateLeaveRequestResponse(leaveRequest, leaveRequest.getEmployee()));
    }
    private void requireNoLockedPayroll(LocalDate start, LocalDate end) {
        for (YearMonth ym = YearMonth.from(start); !ym.isAfter(YearMonth.from(end)); ym = ym.plusMonths(1)) {
            if (payrollLockChecker.isLocked(ym.toString())) {
                throw new AppException("PAYROLL_LOCKED",
                        "Tháng %s đã có bảng lương duyệt/chốt, không duyệt được đơn nghỉ rơi vào tháng này".formatted(ym),
                        HttpStatus.CONFLICT);
            }
        }
    }

    private User getExistingUser(Long userId) {
        return userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));
    }

    private void sendLeaveMail(Employee employee, String subject, String content) {        if (employee.getEmail() == null || employee.getEmail().isBlank()) {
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
            leaveRequest.getRejectReason(),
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
