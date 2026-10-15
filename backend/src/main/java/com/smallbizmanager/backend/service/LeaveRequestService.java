package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.LocalDate;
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

        Long leaveDays = ChronoUnit.DAYS.between(request.startDate(), request.endDate()) + 1 ;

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

        Employee employee = leaveRequest.getEmployee();
        long leaveDays = ChronoUnit.DAYS.between(leaveRequest.getStartDate(), leaveRequest.getEndDate()) + 1;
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
        // Ngày nghỉ hưởng nguyên lương (phép năm, việc riêng) ghi đủ công;
        // không lương/ốm/thai sản ghi công 0
        BigDecimal paid = leaveRequest.getLeaveType() == LeaveType.ANNUAL
                || leaveRequest.getLeaveType() == LeaveType.PERSONAL ? BigDecimal.ONE : BigDecimal.ZERO;
        for (LocalDate date = startDate; !date.isAfter(endDate); date = date.plusDays(1)) {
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
