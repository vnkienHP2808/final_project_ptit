package com.smallbizmanager.backend.service.admin;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.SendMailEvent;
import com.smallbizmanager.backend.dto.request.CreateUserRequest;
import com.smallbizmanager.backend.dto.request.UpdateUserRequest;
import com.smallbizmanager.backend.dto.response.AdminUserResponse;
import com.smallbizmanager.backend.dto.response.EmployeeLinkOption;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Role;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.UserRole;
import com.smallbizmanager.backend.enums.UserStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.RoleRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.UserRoleRepository;
import com.smallbizmanager.backend.util.JwtUtil;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class AdminUserService {

    UserRepository userRepository;
    RoleRepository roleRepository;
    UserRoleRepository userRoleRepository;
    EmployeeRepository employeeRepository;
    PasswordEncoder passwordEncoder;
    ApplicationEventPublisher eventPublisher;
    JwtUtil jwtUtil;

    private static final Set<String> PRIVILEGED_ROLES = Set.of("ADMIN", "OWNER");
    private static final Set<String> HR_ASSIGNABLE_ROLES =
            Set.of("WAREHOUSE_STAFF", "SALES_STAFF", "ACCOUNTANT", "HR_STAFF", "TAX_REVIEWER");

    @Transactional(readOnly = true)
    public Page<AdminUserResponse> getUsers(String search, UserStatus status, String role, boolean includeInactive, Pageable pageable) {
        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";
        String roleCode = (role == null || role.isBlank())
                ? null
                : role.trim().toUpperCase();
        String statusCode = status == null ? null : status.name();

        Page<User> page = userRepository.searchUsers(keyword, statusCode, roleCode, includeInactive, pageable);

        List<String> usernames = page.map(User::getUsername).toList();
        Map<String, List<String>> rolesByUser = usernames.isEmpty()
                ? Map.of()
                : userRepository.findRoleCodesByUsernames(usernames).stream()
                        .collect(Collectors.groupingBy(
                                row -> (String) row[0],
                                Collectors.mapping(row -> (String) row[1], Collectors.toList())
                            )
                        );

        return page.map(user -> new AdminUserResponse(
                        user.getId(),
                        user.getFullName(),
                        user.getUsername(),
                        user.getEmail(),
                        user.getPhone(),
                        user.getStatus(),
                        rolesByUser.getOrDefault(user.getUsername(), List.of()),
                        user.getCreatedAt())
                    );
    }

    @Transactional(readOnly = true)
    public List<EmployeeLinkOption> getLinkableEmployees() {
        return employeeRepository.findByIsDeletedFalseOrderByCodeAsc().stream()
                .map(employee -> new EmployeeLinkOption(
                        employee.getId(),
                        employee.getCode(),
                        employee.getFullName(),
                        employee.getEmail(),
                        employee.getUser() != null ? employee.getUser().getId() : null))
                .toList();
    }

    @Transactional
    public AdminUserResponse createUser(Long creatorId, Set<String> actorRoles, CreateUserRequest request){
        if (userRepository.existsByUsername(request.username())) {
            throw new AppException("USERNAME_ALREADY_EXISTS",
                    "Tên đăng nhập đã tồn tại", HttpStatus.CONFLICT);
        }

        String email = request.email().trim();
        if (userRepository.existsByEmail(email)) {
            throw new AppException("EMAIL_ALREADY_EXISTS",
                    "Email đã tồn tại", HttpStatus.CONFLICT);
        }

        List<Role> roles = checkRoles(request.roles(), actorRoles);

        // link với hồ sơ NV có sẵn (optional)
        // chống user tạo ra 0 có nv dùng / employee không account
        Employee linkedEmployee = null;
        if (request.employeeId() != null) {
            linkedEmployee = employeeRepository.findByIdForUpdate(request.employeeId())
                    .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));
            
            if (Boolean.TRUE.equals(linkedEmployee.getIsDeleted())) {
                throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
            }

            if (linkedEmployee.getUser() != null) {
                throw new AppException("EMPLOYEE_ALREADY_LINKED", "Nhân viên đã có tài khoản", HttpStatus.CONFLICT);
            }
            if (linkedEmployee.getEmail() != null && !linkedEmployee.getEmail().isBlank()
                    && !linkedEmployee.getEmail().equalsIgnoreCase(email)) {
                throw new AppException("EMAIL_MISMATCH", "Email tài khoản phải trùng email hồ sơ nhân viên", HttpStatus.BAD_REQUEST);
            }
            if (linkedEmployee.getEmail() == null || linkedEmployee.getEmail().isBlank()) {
                // employee chưa có email -> lấy email tài khoản sang
                linkedEmployee.setEmail(email);
            }
        }

        User user = new User();
        user.setFullName(request.fullname().trim());
        user.setUsername(request.username().trim());
        user.setPassword(passwordEncoder.encode(request.password()));
        user.setEmail(email);
        user.setPhone(request.phone());
        user.setStatus(UserStatus.ACTIVE);
        user.setCreatedBy(userRepository.getReferenceById(creatorId));

        User savedUser;
        try {
            savedUser = userRepository.save(user);

            List<UserRole> userRoles = roles.stream()
                    .map(role -> {
                        UserRole userRole = new UserRole();
                        userRole.setUser(savedUser);
                        userRole.setRole(role);
                        return userRole;
                    })
                    .toList();
            userRoleRepository.saveAll(userRoles);

            if (linkedEmployee != null) {
                linkedEmployee.setUser(savedUser);
                employeeRepository.save(linkedEmployee);
            }
        } catch (DataIntegrityViolationException ex) {
            String msg = String.valueOf(ex.getMessage()).toLowerCase();
            if (msg.contains("users_email_key")) {
                throw new AppException("EMAIL_ALREADY_EXISTS",
                        "Email đã tồn tại", HttpStatus.CONFLICT);
            }
            throw new AppException("USERNAME_ALREADY_EXISTS",
                    "Tên đăng nhập đã tồn tại", HttpStatus.CONFLICT);
        }

        {
            String content = """
                    Xin chào %s,
                    Đây là thông tin tài khoản đăng nhập vào hệ thống của công ty.

                    Tài khoản đăng nhập: %s
                    Mật khẩu: %s

                    Sau khi đăng nhập vào hệ thống, bạn hãy thực hiện đổi mật khẩu vì an toàn bảo mật của bạn.

                    Cảm ơn bạn đã tham gia cùng chúng tôi!
                    Trân trọng!
                    """.formatted(
                    savedUser.getFullName(),
                    savedUser.getUsername(),
                    request.password());

            eventPublisher.publishEvent(new SendMailEvent(
                    email,
                    "Thông báo về tài khoản sử dụng hệ thống",
                    content)
                );
        }

        return new AdminUserResponse(
                savedUser.getId(),
                savedUser.getFullName(),
                savedUser.getUsername(),
                savedUser.getEmail(),
                savedUser.getPhone(),
                savedUser.getStatus(),
                request.roles().stream()
                    .map(code -> code.trim().toUpperCase())
                    .distinct()
                    .toList(),
                savedUser.getCreatedAt());
    }

    @Transactional
    public AdminUserResponse updateUser(Long updaterId, Set<String> actorRoles, UpdateUserRequest request, Long userId){
        User user = userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "User không tồn tại", HttpStatus.NOT_FOUND));

        Set<String> oldRoleCodes = new HashSet<>(userRepository.findRoleCodesByUsername(user.getUsername()));
        assertCanManageTarget(actorRoles, oldRoleCodes);

        boolean changed = false;
        Set<String> appliedRoleCodes = null;

        if (request.fullname() != null && !request.fullname().isBlank()
                && !Objects.equals(request.fullname().trim(), user.getFullName())) {
            user.setFullName(request.fullname().trim());
            changed = true;
        }
        if (request.phone() != null && !request.phone().isBlank()
                && !Objects.equals(request.phone().trim(), user.getPhone())) {
            user.setPhone(request.phone().trim());
            changed = true;
        }

        if (Boolean.TRUE.equals(request.unlinkEmployee()) && request.employeeId() != null) {
            throw new AppException("INVALID_EMPLOYEE_LINK", "Không thể vừa liên kết vừa bỏ liên kết nhân viên", HttpStatus.BAD_REQUEST);
        }
        if (Boolean.TRUE.equals(request.unlinkEmployee())) {
            Employee current = employeeRepository.findByUserId(userId).orElse(null);
            if (current != null) {
                current.setUser(null);
                employeeRepository.save(current);
                changed = true;
            }
        } else if (request.employeeId() != null) {
            Employee target = employeeRepository.findByIdForUpdate(request.employeeId())
                    .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));

            if (Boolean.TRUE.equals(target.getIsDeleted())) {
                throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
            }
            if (target.getUser() != null && !target.getUser().getId().equals(userId)) {
                throw new AppException("EMPLOYEE_ALREADY_LINKED", "Nhân viên đã có tài khoản khác", HttpStatus.CONFLICT);
            }
            if (target.getEmail() != null && !target.getEmail().isBlank()
                    && !target.getEmail().equalsIgnoreCase(user.getEmail())) {
                throw new AppException("EMAIL_MISMATCH",
                        "Email tài khoản phải trùng email hồ sơ nhân viên", HttpStatus.BAD_REQUEST);
            }

            Employee current = employeeRepository.findByUserId(userId).orElse(null);
            if (current != null && !current.getId().equals(target.getId())) {
                // mỗi tài khoản chỉ gắn tối đa một hồ sơ: gỡ hồ sơ cũ trước khi gắn hồ sơ mới
                current.setUser(null);
                employeeRepository.saveAndFlush(current);
                changed = true;
            }
            if (target.getUser() == null) {
                if (target.getEmail() == null || target.getEmail().isBlank()) {
                    target.setEmail(user.getEmail());
                }
                target.setUser(user);
                employeeRepository.save(target);
                changed = true;
            }
        }

        if (request.roles() != null && !request.roles().isEmpty()) {
            List<Role> roles = checkRoles(request.roles(), actorRoles);
            Set<String> newRoleCodes = roles.stream()
                    .map(Role::getCode)
                    .collect(Collectors.toSet());

            if (!oldRoleCodes.equals(newRoleCodes)) {
                userRoleRepository.deleteAllByUser_Id(userId);
                // Flush the deletes before inserting the new rows; Hibernate
                // otherwise queues inserts first and hits uk_user_roles_user_role.
                userRoleRepository.flush();

                List<UserRole> userRoles = roles.stream()
                    .map(role -> {
                        UserRole userRole = new UserRole();
                        userRole.setUser(user);
                        userRole.setRole(role);
                        return userRole;
                    })
                    .toList();
                userRoleRepository.saveAll(userRoles);

                jwtUtil.deleteAllRefreshTokens(user.getUsername());
                appliedRoleCodes = newRoleCodes;
                changed = true;
            }
        }

        List<String> finalRoles = (appliedRoleCodes != null)
                ? new ArrayList<>(appliedRoleCodes)
                : userRepository.findRoleCodesByUsername(user.getUsername());

        if (!changed) {
            return new AdminUserResponse(
                user.getId(),
                user.getFullName(),
                user.getUsername(),
                user.getEmail(),
                user.getPhone(),
                user.getStatus(),
                finalRoles,
                user.getCreatedAt()
            );
        }

        user.setUpdatedBy(userRepository.getReferenceById(updaterId));
        userRepository.save(user);

        if (user.getEmail() != null && !user.getEmail().isBlank()) {
            String content = """
                    Xin chào %s,
                    Thông tin tài khoản của bạn vừa được quản trị viên cập nhật.

                    Họ tên: %s
                    Số điện thoại: %s
                    Vai trò hiện tại: %s

                    Nếu bạn không yêu cầu thay đổi này, vui lòng liên hệ quản trị viên.

                    Trân trọng!
                    """.formatted(
                    user.getFullName(),
                    user.getFullName(),
                    user.getPhone() != null ? user.getPhone() : "Chưa có",
                    String.join(", ", finalRoles));

            eventPublisher.publishEvent(new SendMailEvent(
                    user.getEmail(),
                    "Thông báo cập nhật tài khoản",
                    content)
                );
        }

        return new AdminUserResponse(
            user.getId(),
            user.getFullName(),
            user.getUsername(),
            user.getEmail(),
            user.getPhone(),
            user.getStatus(),
            finalRoles,
            user.getCreatedAt()
        );
    }

    private List<Role> checkRoles(List<String> roleList, Set<String> actorRoles){
        List<String> roleCodes = roleList.stream()
                .map(code -> code.trim().toUpperCase())
                .distinct()
                .toList();

        if (!isPrivileged(actorRoles)) {
            if (actorRoles == null || !actorRoles.contains("HR_STAFF")) {
                throw new AppException("NOT_ALLOW",
                        "Chỉ ADMIN/OWNER/HR_STAFF được quản lý tài khoản",
                        HttpStatus.FORBIDDEN);
            }
            List<String> forbidden = roleCodes.stream()
                    .filter(code -> !HR_ASSIGNABLE_ROLES.contains(code))
                    .toList();
            if (!forbidden.isEmpty()) {
                throw new AppException("ROLE_NOT_ALLOWED",
                        "Nhân sự không được gán vai trò quản trị: " + String.join(", ", forbidden),
                        HttpStatus.FORBIDDEN);
            }
        }

        List<Role> roles = roleRepository.findByCodeIn(roleCodes);
        if (roles.size() != roleCodes.size()) {
            List<String> notExists = roleCodes.stream()
                    .filter(code -> roles.stream().noneMatch(role -> role.getCode().equals(code)))
                    .toList();
            throw new AppException("ROLE_NOT_FOUND",
                    "Role không tồn tại: " + String.join(", ", notExists), HttpStatus.BAD_REQUEST);
        }

        return roles;
    }

    private boolean isPrivileged(Set<String> actorRoles) {
        return actorRoles != null
                && (actorRoles.contains("ADMIN") || actorRoles.contains("OWNER"));
    }

    private void assertCanManageTarget(Set<String> actorRoles, Set<String> targetRoles) {
        if (isPrivileged(actorRoles)) {
            return;
        }
        boolean targetPrivileged = targetRoles != null
                && targetRoles.stream().anyMatch(PRIVILEGED_ROLES::contains);
        if (targetPrivileged || actorRoles == null || !actorRoles.contains("HR_STAFF")) {
            throw new AppException("NOT_ALLOW",
                    "Chỉ ADMIN/OWNER được thao tác tài khoản quản trị",
                    HttpStatus.FORBIDDEN);
        }
    }

    @Transactional 
    public void lockUser(Long updaterId, Set<String> actorRoles, Long userId){
        if(updaterId.equals(userId)){
            throw new AppException("NOT_ALLOW", "Admin không tự khóa tài khoản mình đang đăng nhập", HttpStatus.FORBIDDEN);
        }

        User user = userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "User không tồn tại", HttpStatus.NOT_FOUND));

        Set<String> targetRoles = new HashSet<>(userRepository.findRoleCodesByUsername(user.getUsername()));
        assertCanManageTarget(actorRoles, targetRoles);

        if (user.getStatus() == UserStatus.LOCKED) {
            return;
        }

        user.setStatus(UserStatus.LOCKED);
        user.setUpdatedBy(userRepository.getReferenceById(updaterId));

        userRepository.save(user);

        jwtUtil.deleteAllRefreshTokens(user.getUsername());

        if (user.getEmail() != null && !user.getEmail().isBlank()) {
            String content = """
                    Xin chào %s,
                    Tài khoản %s của bạn đã bị khóa và không thể đăng nhập vào hệ thống.

                    Vui lòng liên hệ quản trị viên để biết thêm chi tiết.

                    Trân trọng!
                    """.formatted(user.getFullName(), user.getUsername());

            eventPublisher.publishEvent(new SendMailEvent(
                    user.getEmail(),
                    "Thông báo khóa tài khoản",
                    content)
                );
        }
    }

    @Transactional
    public void unlockUser(Long updaterId, Set<String> actorRoles, Long userId){
        User user = userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "User không tồn tại", HttpStatus.NOT_FOUND));

        Set<String> targetRoles = new HashSet<>(userRepository.findRoleCodesByUsername(user.getUsername()));
        assertCanManageTarget(actorRoles, targetRoles);

        if (user.getStatus() == UserStatus.ACTIVE) {
            return;
        }

        user.setStatus(UserStatus.ACTIVE);
        user.setUpdatedBy(userRepository.getReferenceById(updaterId));

        userRepository.save(user);

        if (user.getEmail() != null && !user.getEmail().isBlank()) {
            String content = """
                    Xin chào %s,
                    Tài khoản %s của bạn đã được mở khóa và có thể đăng nhập lại bình thường.

                    Trân trọng!
                    """.formatted(user.getFullName(), user.getUsername());

            eventPublisher.publishEvent(new SendMailEvent(
                    user.getEmail(),
                    "Thông báo mở khóa tài khoản",
                    content)
                );
        }
    }

    @Transactional
    public void deactivateUser(Long updaterId, Set<String> actorRoles, Long userId){
        if(updaterId.equals(userId)){
            throw new AppException("NOT_ALLOW", "Admin không tự vô hiệu hoá tài khoản mình đang đăng nhập", HttpStatus.FORBIDDEN);
        }

        User user = userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "User không tồn tại", HttpStatus.NOT_FOUND));

        Set<String> targetRoles = new HashSet<>(userRepository.findRoleCodesByUsername(user.getUsername()));
        assertCanManageTarget(actorRoles, targetRoles);

        if (user.getStatus() == UserStatus.INACTIVE) {
            return;
        }

        user.setStatus(UserStatus.INACTIVE);
        user.setUpdatedBy(userRepository.getReferenceById(updaterId));
        userRepository.save(user);

        // Thu hồi toàn bộ phiên đăng nhập để tài khoản không tiếp tục sử dụng token cũ
        jwtUtil.deleteAllRefreshTokens(user.getUsername());

        if (user.getEmail() != null && !user.getEmail().isBlank()) {
            String content = """
                    Xin chào %s,
                    Tài khoản %s của bạn đã được vô hiệu hoá và không thể đăng nhập vào hệ thống.

                    Dữ liệu tài khoản vẫn được lưu lại. Vui lòng liên hệ quản trị viên nếu cần kích hoạt lại.

                    Trân trọng!
                    """.formatted(user.getFullName(), user.getUsername());

            eventPublisher.publishEvent(new SendMailEvent(
                    user.getEmail(),
                    "Thông báo vô hiệu hoá tài khoản",
                    content)
                );
        }
    }
}
