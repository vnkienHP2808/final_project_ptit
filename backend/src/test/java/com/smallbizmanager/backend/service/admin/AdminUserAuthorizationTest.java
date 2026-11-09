package com.smallbizmanager.backend.service.admin;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.Set;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;

import com.smallbizmanager.backend.dto.request.CreateUserRequest;
import com.smallbizmanager.backend.dto.request.UpdateUserRequest;
import com.smallbizmanager.backend.dto.response.AdminUserResponse;
import com.smallbizmanager.backend.entity.Role;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.UserStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.RoleRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.UserRoleRepository;
import com.smallbizmanager.backend.util.JwtUtil;

@ExtendWith(MockitoExtension.class)
class AdminUserAuthorizationTest {

    @Mock UserRepository userRepository;
    @Mock RoleRepository roleRepository;
    @Mock UserRoleRepository userRoleRepository;
    @Mock EmployeeRepository employeeRepository;
    @Mock PasswordEncoder passwordEncoder;
    @Mock ApplicationEventPublisher eventPublisher;
    @Mock JwtUtil jwtUtil;

    @InjectMocks AdminUserService adminUserService;

    User actor;
    User target;
    Role adminRole;
    Role salesRole;

    @BeforeEach
    void setUp() {
        actor = user(1L, "admin", "Quản trị viên");
        target = user(5L, "sales1", "Nhân viên bán hàng");

        adminRole = role(1L, "ADMIN");
        salesRole = role(2L, "SALES_STAFF");
    }

    @Test
    void hrStaffCannotCreateAdminAccount() {
        CreateUserRequest request = createRequest(List.of("ADMIN"));

        AppException ex = assertThrows(AppException.class,
                () -> adminUserService.createUser(1L, Set.of("HR_STAFF"), request));

        assertEquals("ROLE_NOT_ALLOWED", ex.getCode());
        assertEquals(HttpStatus.FORBIDDEN, ex.getStatus());
        verify(userRepository, never()).save(any(User.class));
    }

    @Test
    void hrStaffCannotUpdateAdminAccount() {
        when(userRepository.findById(5L)).thenReturn(Optional.of(target));
        when(userRepository.findRoleCodesByUsername("sales1")).thenReturn(List.of("ADMIN"));

        AppException ex = assertThrows(AppException.class,
                () -> adminUserService.updateUser(1L, Set.of("HR_STAFF"),
                        new UpdateUserRequest("Tên mới", null, null, null), 5L));

        assertEquals("NOT_ALLOW", ex.getCode());
        assertEquals(HttpStatus.FORBIDDEN, ex.getStatus());
        verify(userRepository, never()).save(any(User.class));
    }

    @Test
    void hrStaffCannotLockOwnerAccount() {
        when(userRepository.findById(5L)).thenReturn(Optional.of(target));
        when(userRepository.findRoleCodesByUsername("sales1")).thenReturn(List.of("OWNER"));

        AppException ex = assertThrows(AppException.class,
                () -> adminUserService.lockUser(1L, Set.of("HR_STAFF"), 5L));

        assertEquals("NOT_ALLOW", ex.getCode());
        assertEquals(HttpStatus.FORBIDDEN, ex.getStatus());
        verify(userRepository, never()).save(any(User.class));
    }

    @Test
    void hrStaffCannotDeactivateOwnerAccount() {
        when(userRepository.findById(5L)).thenReturn(Optional.of(target));
        when(userRepository.findRoleCodesByUsername("sales1")).thenReturn(List.of("OWNER"));

        AppException ex = assertThrows(AppException.class,
                () -> adminUserService.deactivateUser(1L, Set.of("HR_STAFF"), 5L));

        assertEquals("NOT_ALLOW", ex.getCode());
        assertEquals(HttpStatus.FORBIDDEN, ex.getStatus());
        verify(userRepository, never()).save(any(User.class));
    }

    @Test
    void adminCannotDeactivateSelf() {
        AppException ex = assertThrows(AppException.class,
                () -> adminUserService.deactivateUser(5L, Set.of("ADMIN"), 5L));

        assertEquals("NOT_ALLOW", ex.getCode());
        assertEquals(HttpStatus.FORBIDDEN, ex.getStatus());
        verify(userRepository, never()).findById(any());
    }

    @Test
    void adminCanDeactivateStaffAccount() {
        when(userRepository.findById(5L)).thenReturn(Optional.of(target));
        when(userRepository.findRoleCodesByUsername("sales1")).thenReturn(List.of("SALES_STAFF"));
        when(userRepository.getReferenceById(1L)).thenReturn(actor);

        adminUserService.deactivateUser(1L, Set.of("ADMIN"), 5L);

        assertEquals(UserStatus.INACTIVE, target.getStatus());
        verify(userRepository).save(target);
        verify(jwtUtil).deleteAllRefreshTokens("sales1");
    }

    @Test
    void hrStaffCannotAssignAdminRoleWhileUpdatingStaffAccount() {
        when(userRepository.findById(5L)).thenReturn(Optional.of(target));
        when(userRepository.findRoleCodesByUsername("sales1")).thenReturn(List.of("SALES_STAFF"));

        AppException ex = assertThrows(AppException.class,
                () -> adminUserService.updateUser(1L, Set.of("HR_STAFF"),
                        new UpdateUserRequest(null, null, List.of("ADMIN"), null), 5L));

        assertEquals("ROLE_NOT_ALLOWED", ex.getCode());
        assertEquals(HttpStatus.FORBIDDEN, ex.getStatus());
        verify(userRepository, never()).save(any(User.class));
    }

    @Test
    void hrStaffCanUpdateStaffProfile() {
        target.setFullName("Tên cũ");
        when(userRepository.findById(5L)).thenReturn(Optional.of(target));
        when(userRepository.findRoleCodesByUsername("sales1")).thenReturn(List.of("SALES_STAFF"));
        when(userRepository.save(any(User.class))).thenAnswer(invocation -> invocation.getArgument(0));

        AdminUserResponse response = adminUserService.updateUser(1L, Set.of("HR_STAFF"),
                new UpdateUserRequest("Tên mới", null, null, null), 5L);

        assertEquals("Tên mới", response.fullName());
        verify(userRepository).save(target);
    }

    @Test
    void adminCanCreateAdminAccount() {
        when(roleRepository.findByCodeIn(List.of("ADMIN"))).thenReturn(List.of(adminRole));
        when(passwordEncoder.encode("secret1")).thenReturn("encoded");
        when(userRepository.getReferenceById(1L)).thenReturn(actor);
        when(userRepository.save(any(User.class))).thenAnswer(invocation -> {
            User saved = invocation.getArgument(0);
            saved.setId(99L);
            saved.setCreatedAt(Instant.now());
            return saved;
        });

        AdminUserResponse response = adminUserService.createUser(1L, Set.of("ADMIN"),
                createRequest(List.of("ADMIN")));

        assertTrue(response.roles().contains("ADMIN"));
        verify(userRepository).save(any(User.class));
    }

    @Test
    void explicitUnlinkClearsEmployeeWithoutChangingRoles() {
        Employee employee = new Employee();
        employee.setUser(target);
        when(userRepository.findById(5L)).thenReturn(Optional.of(target));
        when(userRepository.findRoleCodesByUsername("sales1")).thenReturn(List.of("SALES_STAFF"));
        when(employeeRepository.findByUserId(5L)).thenReturn(Optional.of(employee));
        when(userRepository.save(any(User.class))).thenAnswer(invocation -> invocation.getArgument(0));

        AdminUserResponse response = adminUserService.updateUser(1L, Set.of("ADMIN"),
                new UpdateUserRequest(null, null, null, null, true), 5L);

        assertNull(employee.getUser());
        assertEquals(List.of("SALES_STAFF"), response.roles());
        verify(employeeRepository).save(employee);
        verify(jwtUtil, never()).deleteAllRefreshTokens(any());
    }

    @Test
    void omittedUnlinkKeepsExistingEmployeeLink() {
        when(userRepository.findById(5L)).thenReturn(Optional.of(target));
        when(userRepository.findRoleCodesByUsername("sales1")).thenReturn(List.of("SALES_STAFF"));

        adminUserService.updateUser(1L, Set.of("ADMIN"),
                new UpdateUserRequest(null, null, null, null), 5L);

        verify(employeeRepository, never()).findByUserId(any());
        verify(employeeRepository, never()).save(any());
    }

    @Test
    void linkingAndUnlinkingTogetherIsRejected() {
        when(userRepository.findById(5L)).thenReturn(Optional.of(target));
        when(userRepository.findRoleCodesByUsername("sales1")).thenReturn(List.of("SALES_STAFF"));

        AppException ex = assertThrows(AppException.class,
                () -> adminUserService.updateUser(1L, Set.of("ADMIN"),
                        new UpdateUserRequest(null, null, null, 8L, true), 5L));

        assertEquals("INVALID_EMPLOYEE_LINK", ex.getCode());
        verify(employeeRepository, never()).save(any());
    }

    private User user(Long id, String username, String fullName) {
        User user = new User();
        user.setId(id);
        user.setUsername(username);
        user.setFullName(fullName);
        user.setEmail(username + "@smallbiz.local");
        user.setStatus(UserStatus.ACTIVE);
        user.setCreatedAt(Instant.parse("2026-01-01T00:00:00Z"));
        return user;
    }

    private Role role(Long id, String code) {
        Role role = new Role();
        role.setId(id);
        role.setCode(code);
        role.setName(code);
        return role;
    }

    private CreateUserRequest createRequest(List<String> roles) {
        return new CreateUserRequest(
                "Người dùng mới",
                "newuser",
                "secret1",
                "newuser@smallbiz.local",
                "0900000000",
                roles,
                null);
    }
}
