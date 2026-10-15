package com.smallbizmanager.backend.controller;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.RejectLeaveRequest;
import com.smallbizmanager.backend.dto.request.RequestLeave;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.CreateLeaveRequestResponse;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.LeaveRequestService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController 
@RequestMapping("/api/leave-requests")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Validated 
public class LeaveRequestController {

    LeaveRequestService leaveRequestService;

    @PostMapping("")
    @PreAuthorize("isAuthenticated()")
    public ApiResponse<CreateLeaveRequestResponse> createLeaveRequest(
        @Valid @RequestBody RequestLeave request,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        return ApiResponse.<CreateLeaveRequestResponse>builder()
                        .code(201)
                        .message("Tạo yêu cầu nghỉ phép thành công")
                        .data(leaveRequestService.createSelfLeave(request, me.getUserId(), me.getEmployeeId()))
                        .build();
    }

    @PostMapping("/on-behalf")
    @PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
    public ApiResponse<CreateLeaveRequestResponse> createOnBehalfLeave(
        @Valid @RequestBody RequestLeave request,
        @RequestParam(name = "employeeId") Long targetEmployeeId,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        return ApiResponse.<CreateLeaveRequestResponse>builder()
                        .code(201)
                        .message("Đăng ký nghỉ hộ thành công")
                        .data(leaveRequestService.createOnBehalfLeave(request, targetEmployeeId, me.getUserId()))
                        .build();
    }

    // dành cho admin xem danh sách
    @GetMapping("/admin")
    @PreAuthorize("hasAnyRole('ADMIN', 'OWNER')") 
    public ApiResponse<Page<CreateLeaveRequestResponse>> getListLeaveRequest(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size,
        @RequestParam(name = "status", required = false) LeaveStatus status
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.DESC, "createdAt"));

        Page<CreateLeaveRequestResponse> data = leaveRequestService.getListLeaveRequest(status, pageable);
        return ApiResponse.<Page<CreateLeaveRequestResponse>>builder()
                        .code(200)
                        .message("Lấy danh sách yêu cầu nghỉ phép thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
    public ApiResponse<CreateLeaveRequestResponse> getLeaveRequestDetail(@PathVariable(name = "id") Long id){

        return  ApiResponse.<CreateLeaveRequestResponse>builder()
                        .code(200)
                        .message("Xem chi tiết phiếu nghỉ thành công")
                        .data(leaveRequestService.getLeaveRequestDetail(id))
                        .build();
    }

    @PutMapping("/approve/{id}")
    @PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
    public ApiResponse<CreateLeaveRequestResponse> approveLeaveRequest(
        @PathVariable(name = "id") Long id,
        @AuthenticationPrincipal CustomUserDetails me){

        CreateLeaveRequestResponse data = leaveRequestService.approveLeave(id, me.getUserId());
        return ApiResponse.<CreateLeaveRequestResponse>builder()
                            .code(200)
                            .message("Duyệt đơn nghỉ phép thành công")
                            .data(data)
                            .build();
    }

    @PutMapping("/reject/{id}")
    @PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
    public ApiResponse<CreateLeaveRequestResponse> rejectLeaveRequest(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody RejectLeaveRequest request,
        @AuthenticationPrincipal CustomUserDetails me){

        CreateLeaveRequestResponse data = leaveRequestService.rejectLeave(id, request, me.getUserId());
        return ApiResponse.<CreateLeaveRequestResponse>builder()
                            .code(200)
                            .message("Từ chối đơn nghỉ phép thành công")
                            .data(data)
                            .build();
    }

    @PutMapping("/cancel/{id}")
    @PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
    public ApiResponse<CreateLeaveRequestResponse> cancelLeaveRequest(
        @PathVariable(name = "id") Long id,
        @AuthenticationPrincipal CustomUserDetails me){

        CreateLeaveRequestResponse data = leaveRequestService.cancelLeave(id, me.getUserId());
        return ApiResponse.<CreateLeaveRequestResponse>builder()
                            .code(200)
                            .message("Hủy đơn nghỉ phép thành công")
                            .data(data)
                            .build();
    }

    @GetMapping("/employee")
    @PreAuthorize("isAuthenticated()")
    public ApiResponse<Page<CreateLeaveRequestResponse>> getLeaveRequestsEmployee(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size,
        @RequestParam(name = "status", required = false) LeaveStatus status,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.DESC, "createdAt"));

        Page<CreateLeaveRequestResponse> data = leaveRequestService.getLeaveRequestsEmployee(me.getEmployeeId(), status, pageable);
        return ApiResponse.<Page<CreateLeaveRequestResponse>>builder()
                        .code(200)
                        .message("Lấy danh sách yêu cầu nghỉ phép thành công")
                        .data(data)
                        .build();
    }
}
