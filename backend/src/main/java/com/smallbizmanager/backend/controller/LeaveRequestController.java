package com.smallbizmanager.backend.controller;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.RequestLeave;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.CreateLeaveRequestResponse;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.LeaveRequestService;

import jakarta.validation.Valid;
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
    public ApiResponse<CreateLeaveRequestResponse> createLeaveRequest(
        @Valid @RequestBody RequestLeave request,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        return ApiResponse.<CreateLeaveRequestResponse>builder()
                        .code(201)
                        .message("Tạo yêu cầu nghỉ phép thành công")
                        .data(leaveRequestService.createLeaveRequest(request, me.getEmployeeId()))
                        .build();
    }
}
