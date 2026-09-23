package com.smallbizmanager.backend.controller.admin;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.CreateUserRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.admin.AdminUserResponse;
import com.smallbizmanager.backend.enums.UserStatus;
import com.smallbizmanager.backend.service.admin.AdminUserService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/admin/users")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class AdminUserController {

    AdminUserService adminUserService;

    @GetMapping
    public ApiResponse<Page<AdminUserResponse>> getUsers(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size,
        @RequestParam(name = "search", required = false) String search,
        @RequestParam(name = "status", required = false) UserStatus status,
        @RequestParam(name = "role", required = false) String role
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "id"));

        Page<AdminUserResponse> data = adminUserService.getUsers(search, status, role, pageable);
        return ApiResponse.<Page<AdminUserResponse>>builder()
                        .code(200)
                        .message("Lấy danh sách người dùng thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("/create")
    public ApiResponse<AdminUserResponse> createUser(@Valid @RequestBody CreateUserRequest request){

        AdminUserResponse data = adminUserService.createUser(request);
        return ApiResponse.<AdminUserResponse>builder()
                        .code(200)
                        .message("Thêm mới người dùng thành công")
                        .data(data)
                        .build();
    }

}
