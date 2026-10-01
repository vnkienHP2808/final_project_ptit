package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.temporal.ChronoUnit;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.RequestLeave;
import com.smallbizmanager.backend.dto.response.CreateLeaveRequestResponse;
import com.smallbizmanager.backend.dto.response.CreateLeaveRequestResponse.EmployeeRecord;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.LeaveRequestRepository;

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

    @Transactional
    public CreateLeaveRequestResponse createLeaveRequest(RequestLeave request, Long employeeId){
        Employee employee = employeeRepository.findByIdAndIsDeletedFalse(employeeId)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Nhân viên hiện không còn trong hệ thống", HttpStatus.NOT_FOUND));

        if(request.starDate().isAfter(request.endDate())){
            throw new AppException("DAY_CONFLICT", "Ngày bắt đầu không được sau ngày kết thúc", HttpStatus.CONFLICT);
        }

        Long leaveDays = ChronoUnit.DAYS.between(request.starDate(), request.endDate()) + 1 ;
        if(employee.getLeaveBalance().compareTo(BigDecimal.valueOf(leaveDays)) < 0){
            throw new AppException("DAY_NOT_EOUNGH", "Bạn không còn đủ số ngày nghỉ phép", HttpStatus.BAD_REQUEST);
        }

        LeaveRequest leaveRequest = new LeaveRequest();
        leaveRequest.setEmployee(employee);
        leaveRequest.setLeaveType(request.leaveType());
        leaveRequest.setStartDate(request.starDate());
        leaveRequest.setEndDate(request.endDate());
        leaveRequest.setReason(request.reason());

        leaveRequestRepository.save(leaveRequest);

        CreateLeaveRequestResponse.EmployeeRecord record = new EmployeeRecord(
            employee.getId(),
            employee.getCode(),
            employee.getFullName(),
            employee.getGender(),
            employee.getDob(),
            employee.getPhone(),
            employee.getEmail(),
            employee.getDepartment(),
            employee.getPosition()
        );

        return new CreateLeaveRequestResponse(
            leaveRequest.getId(),
            leaveRequest.getLeaveType(),
            leaveRequest.getStartDate(),
            leaveRequest.getEndDate(),
            leaveRequest.getReason(),
            leaveRequest.getStatus(),
            record
        );
    }
}
