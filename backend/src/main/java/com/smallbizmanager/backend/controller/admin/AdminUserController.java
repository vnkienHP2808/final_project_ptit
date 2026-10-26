package com.smallbizmanager.backend.controller.admin;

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

import com.smallbizmanager.backend.dto.request.CreateUserRequest;
import com.smallbizmanager.backend.dto.request.UpdateUserRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.AdminUserResponse;
import com.smallbizmanager.backend.dto.response.EmployeeLinkOption;
import com.smallbizmanager.backend.enums.UserStatus;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.admin.AdminUserService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/admin/users")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER', 'HR_STAFF')")
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@Validated 
public class AdminUserController {

    AdminUserService adminUserService;

    @GetMapping
    public ApiResponse<Page<AdminUserResponse>> getUsers(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size,
        @RequestParam(name = "search", required = false) String search,
        @RequestParam(name = "status", required = false) UserStatus status,
        @RequestParam(name = "role", required = false) String role,
        @RequestParam(name = "includeInactive", required = false, defaultValue = "false") boolean includeInactive
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "id"));

        Page<AdminUserResponse> data = adminUserService.getUsers(search, status, role, includeInactive, pageable);
        return ApiResponse.<Page<AdminUserResponse>>builder()
                        .code(200)
                        .message("Lấy danh sách người dùng thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("/linkable-employees")
    public ApiResponse<java.util.List<EmployeeLinkOption>> getLinkableEmployees() {
        return ApiResponse.<java.util.List<EmployeeLinkOption>>builder()
                        .code(200)
                        .message("Lấy danh sách nhân viên có thể liên kết thành công")
                        .data(adminUserService.getLinkableEmployees())
                        .build();
    }

    @PostMapping("")
    public ApiResponse<AdminUserResponse> createUser(
            @AuthenticationPrincipal CustomUserDetails me,
            @Valid @RequestBody CreateUserRequest request){

        AdminUserResponse data = adminUserService.createUser(me.getUserId(), me.getRoleCodes(), request);
        return ApiResponse.<AdminUserResponse>builder()
                        .code(201)
                        .message("Thêm mới người dùng thành công")
                        .data(data)
                        .build();
    }

    @PutMapping("/{userId}")
    public ApiResponse<AdminUserResponse> updateUser(
            @AuthenticationPrincipal CustomUserDetails me,
            @Valid @RequestBody UpdateUserRequest request,
            @PathVariable(name = "userId") Long userId){

        AdminUserResponse data = adminUserService.updateUser(me.getUserId(), me.getRoleCodes(), request, userId);
        return ApiResponse.<AdminUserResponse>builder()
                    .code(200)
                    .message("Cập nhật thông tin người dùng thành công")
                    .data(data)
                    .build();
    }

    @PostMapping("/lock/{userId}")
    public ApiResponse<?> lockUser(
        @PathVariable(name = "userId") Long userId,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        adminUserService.lockUser(me.getUserId(), me.getRoleCodes(), userId);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Khóa tài khoản thành công")
                        .data(null)
                        .build();
    }

    @PostMapping("/unlock/{userId}")
    public ApiResponse<?> unlockUser(
        @PathVariable(name = "userId") Long userId,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        adminUserService.unlockUser(me.getUserId(), me.getRoleCodes(), userId);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Mở khóa tài khoản thành công")
                        .data(null)
                        .build();
    }

    @PostMapping("/deactivate/{userId}")
    public ApiResponse<?> deactivateUser(
        @PathVariable(name = "userId") Long userId,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        adminUserService.deactivateUser(me.getUserId(), me.getRoleCodes(), userId);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Vô hiệu hoá tài khoản thành công")
                        .data(null)
                        .build();
    }
}
