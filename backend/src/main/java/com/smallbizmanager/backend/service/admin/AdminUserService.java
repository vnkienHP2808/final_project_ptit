package com.smallbizmanager.backend.service.admin;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.SendMailEvent;
import com.smallbizmanager.backend.dto.request.CreateUserRequest;
import com.smallbizmanager.backend.dto.response.admin.AdminUserResponse;
import com.smallbizmanager.backend.entity.Role;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.UserRole;
import com.smallbizmanager.backend.enums.UserStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.RoleRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.UserRoleRepository;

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
    PasswordEncoder passwordEncoder;
    ApplicationEventPublisher eventPublisher;

    @Transactional(readOnly = true)
    public Page<AdminUserResponse> getUsers(String search, UserStatus status, String role, Pageable pageable) {
        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";
        String roleCode = (role == null || role.isBlank())
                ? null
                : role.trim().toUpperCase();

        Page<User> page = userRepository.searchUsers(keyword, status, roleCode, pageable);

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

    @Transactional
    public AdminUserResponse createUser(CreateUserRequest request){
        if (userRepository.existsByUsername(request.username())) {
            throw new AppException("USERNAME_ALREADY_EXISTS",
                    "Tên đăng nhập đã tồn tại", HttpStatus.CONFLICT);
        }
        if (request.email() != null && !request.email().isBlank()
                && userRepository.existsByEmail(request.email())) {
            throw new AppException("EMAIL_ALREADY_EXISTS",
                    "Email đã tồn tại", HttpStatus.CONFLICT);
        }

        List<String> roleCodes = request.roles().stream()
                .map(code -> code.trim().toUpperCase())
                .distinct()
                .toList();
        List<Role> roles = roleRepository.findByCodeIn(roleCodes);
        if (roles.size() != roleCodes.size()) {
            List<String> notExists = roleCodes.stream()
                    .filter(code -> roles.stream().noneMatch(role -> role.getCode().equals(code)))
                    .toList();
            throw new AppException("ROLE_NOT_FOUND",
                    "Role không tồn tại: " + String.join(", ", notExists), HttpStatus.BAD_REQUEST);
        }

        User user = new User();
        user.setFullName(request.fullname().trim());
        user.setUsername(request.username().trim());
        user.setPassword(passwordEncoder.encode(request.password()));
        user.setEmail(request.email());
        user.setPhone(request.phone());
        user.setStatus(UserStatus.ACTIVE);
        User savedUser = userRepository.save(user);

        List<UserRole> userRoles = roles.stream()
                .map(role -> {
                    UserRole userRole = new UserRole();
                    userRole.setUser(savedUser);
                    userRole.setRole(role);
                    return userRole;
                })
                .toList();
        userRoleRepository.saveAll(userRoles);

        if (request.email() != null && !request.email().isBlank()) {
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
                    request.email(),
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
                roleCodes,
                savedUser.getCreatedAt());
    }
}
