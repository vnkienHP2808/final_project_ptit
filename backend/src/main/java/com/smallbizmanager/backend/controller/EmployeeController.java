package com.smallbizmanager.backend.controller;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.MediaType;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.CreateEmployeeRequest;
import com.smallbizmanager.backend.dto.request.LinkUserRequest;
import com.smallbizmanager.backend.dto.request.UpdateEmployeeRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.EmployeeResponse;
import com.smallbizmanager.backend.dto.response.LinkUserResponse;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.EmployeeService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/employees")
@PreAuthorize("hasAnyRole('OWNER', 'HR_STAFF')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class EmployeeController {

    EmployeeService employeeService;
    @GetMapping("")
    public ApiResponse<Page<EmployeeResponse>> getEmployees(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size,
        @RequestParam(name = "search", required = false) String search,
        @RequestParam(name = "department", required = false) String department,
        @RequestParam(name = "contractType", required = false) ContractType contractType,
        @RequestParam(name = "workingOnly", required = false) Boolean workingOnly
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "id"));

        Page<EmployeeResponse> data = employeeService.getEmployees(search, department, contractType, workingOnly, pageable);

        return ApiResponse.<Page<EmployeeResponse>>builder()
                        .code(200)
                        .message("Lấy danh sách nhân viên thành công")
                        .data(data)
                        .build();
    }

    // gửi multipart/form-data: "data" là JSON, "contractFile"/"photo" là file
    @PostMapping(value = "", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ApiResponse<EmployeeResponse> createEmployee(
            @AuthenticationPrincipal CustomUserDetails me,
            @RequestPart(name = "data") @Valid CreateEmployeeRequest request,
            @RequestPart(name = "contractFile", required = false) MultipartFile contractFile,
            @RequestPart(name = "photo", required = false) MultipartFile photo) {

        EmployeeResponse data = employeeService.createEmployee(request, contractFile, photo, me.getUserId());
        return ApiResponse.<EmployeeResponse>builder()
                        .code(201)
                        .message("Tạo hồ sơ nhân viên thành công")
                        .data(data)
                        .build();
    }

    // Hồ sơ JSON thuần (frontend hiện dùng); file tải lên qua các endpoint riêng bên dưới
    @PostMapping(value = "", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ApiResponse<EmployeeResponse> createEmployeeJson(
            @AuthenticationPrincipal CustomUserDetails me,
            @Valid @RequestBody CreateEmployeeRequest request) {

        EmployeeResponse data = employeeService.createEmployee(request, null, null, me.getUserId());
        return ApiResponse.<EmployeeResponse>builder()
                        .code(201)
                        .message("Tạo hồ sơ nhân viên thành công")
                        .data(data)
                        .build();
    }

    @PutMapping(value = "/{id}", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ApiResponse<EmployeeResponse> updateEmployee(
        @PathVariable(name = "id") Long id,
        @RequestPart(name = "data") @Valid UpdateEmployeeRequest request,
        @RequestPart(name = "photo", required = false) MultipartFile photo,
        @AuthenticationPrincipal CustomUserDetails me) {

        EmployeeResponse data = employeeService.updateEmployee(id, request, photo, me.getUserId());
        return ApiResponse.<EmployeeResponse>builder()
                        .code(200)
                        .message("Cập nhật hồ sơ nhân viên thành công")
                        .data(data)
                        .build();
    }

    @PutMapping(value = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ApiResponse<EmployeeResponse> updateEmployeeJson(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody UpdateEmployeeRequest request,
        @AuthenticationPrincipal CustomUserDetails me) {

        EmployeeResponse data = employeeService.updateEmployee(id, request, null, me.getUserId());
        return ApiResponse.<EmployeeResponse>builder()
                        .code(200)
                        .message("Cập nhật hồ sơ nhân viên thành công")
                        .data(data)
                        .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> deleteEmployee(
        @PathVariable(name = "id") Long id,
        @AuthenticationPrincipal CustomUserDetails me) {

        employeeService.deleteEmployee(id, me.getUserId());
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Xóa nhân viên thành công")
                        .data(null)
                        .build();
    }

    @PutMapping(value = "/{id}/contract", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ApiResponse<EmployeeResponse> replaceContract(
            @AuthenticationPrincipal CustomUserDetails me,
            @PathVariable(name = "id") Long id,
            @RequestPart(name = "file") MultipartFile file) {

        EmployeeResponse data = employeeService.replaceContract(id, file, me.getUserId());
        return ApiResponse.<EmployeeResponse>builder()
                        .code(200)
                        .message("Cập nhật hợp đồng lao động thành công")
                        .data(data)
                        .build();
    }

    @PutMapping(value = "/{id}/photo", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ApiResponse<EmployeeResponse> replacePhoto(
            @AuthenticationPrincipal CustomUserDetails me,
            @PathVariable(name = "id") Long id,
            @RequestPart(name = "file") MultipartFile file) {

        EmployeeResponse data = employeeService.replacePhoto(id, file, me.getUserId());
        return ApiResponse.<EmployeeResponse>builder()
                        .code(200)
                        .message("Cập nhật ảnh nhân viên thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("/{id}/link-user")
    public ApiResponse<LinkUserResponse> linkUser(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody LinkUserRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        LinkUserResponse data = employeeService.linkUser(id, request, me.getUserId());
        return ApiResponse.<LinkUserResponse>builder()
                        .code(200)
                        .message("Thêm tài khoản hệ thống cho nhân viên thành công")
                        .data(data)
                        .build();
    }

    // gỡ link khi gán nhầm (user cũ bị vô hiệu hóa)
    @PostMapping("/{id}/unlink")
    public ApiResponse<Void> unlinkUser(
        @PathVariable(name = "id") Long id,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        employeeService.unlinkUser(id, me.getUserId());
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Gỡ tài khoản khỏi nhân viên thành công")
                        .data(null)
                        .build();
    }
}
