package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.security.crypto.password.PasswordEncoder;

import com.smallbizmanager.backend.dto.SendMailEvent;
import com.smallbizmanager.backend.dto.request.LinkUserRequest;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Role;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.UserStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.RoleRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.UserRoleRepository;
import com.smallbizmanager.backend.util.CodeGenerator;
import com.smallbizmanager.backend.util.JwtUtil;

// Vòng đời link -> unlink -> link lại tài khoản NV (mock repository, không cần DB)
@ExtendWith(MockitoExtension.class)
class EmployeeLinkCycleTest {

    @Mock EmployeeRepository employeeRepository;
    @Mock AttachmentService attachmentService;
    @Mock CodeGenerator codeGenerator;
    @Mock UserRepository userRepository;
    @Mock RoleRepository roleRepository;
    @Mock UserRoleRepository userRoleRepository;
    @Mock PasswordEncoder passwordEncoder;
    @Mock ApplicationEventPublisher eventPublisher;
    @Mock JwtUtil jwtUtil;

    @InjectMocks EmployeeService employeeService;

    Employee employee;
    Role salesRole;

    @BeforeEach
    void setup() {
        employee = new Employee();
        employee.setId(1L);
        employee.setCode("NV-00001");
        employee.setFullName("Nguyen Van A");
        employee.setEmail("nv-a@smallbiz.local");
        employee.setPhone("0900000001");
        employee.setIsDeleted(false);

        salesRole = new Role();
        salesRole.setId(10L);
        salesRole.setCode("SALES_STAFF");
    }

    private void stubRoles() {
        when(roleRepository.findByCodeIn(List.of("SALES_STAFF"))).thenReturn(List.of(salesRole));
    }

    @Test
    void link_createsNewUser_whenEmailUnused() {
        when(employeeRepository.findByIdForUpdate(1L)).thenReturn(Optional.of(employee));
        when(userRepository.findByEmail("nv-a@smallbiz.local")).thenReturn(Optional.empty());
        when(userRepository.existsByUsername("NV-00001")).thenReturn(false);
        stubRoles();
        when(passwordEncoder.encode(any())).thenReturn("ENC");
        when(userRepository.getReferenceById(9L)).thenReturn(new User());
        when(userRepository.save(any(User.class))).thenAnswer(i -> i.getArgument(0));
        when(userRoleRepository.saveAll(anyList())).thenAnswer(i -> i.getArgument(0));
        when(employeeRepository.save(any(Employee.class))).thenAnswer(i -> i.getArgument(0));

        employeeService.linkUser(1L, new LinkUserRequest(List.of("SALES_STAFF")), 9L);

        assertTrue(employee.getUser() != null);
        assertEquals("NV-00001", employee.getUser().getUsername());
        assertEquals(UserStatus.ACTIVE, employee.getUser().getStatus());
        verify(userRoleRepository, never()).deleteAllByUser_Id(any());
        verify(eventPublisher).publishEvent(any(SendMailEvent.class));
    }

    @Test
    void link_reusesOrphanInactiveUser_afterUnlink() {
        // User mồ côi tạo từ màn hình admin nên username tự đặt, khác mã NV
        User orphan = new User();
        orphan.setId(99L);
        orphan.setUsername("kien.sales");
        orphan.setEmail("nv-a@smallbiz.local");
        orphan.setStatus(UserStatus.INACTIVE);

        when(employeeRepository.findByIdForUpdate(1L)).thenReturn(Optional.of(employee));
        when(userRepository.findByEmail("nv-a@smallbiz.local")).thenReturn(Optional.of(orphan));
        when(employeeRepository.findByUserId(99L)).thenReturn(Optional.empty());
        stubRoles();
        when(passwordEncoder.encode(any())).thenReturn("ENC2");
        when(userRepository.getReferenceById(9L)).thenReturn(new User());
        when(userRepository.save(any(User.class))).thenAnswer(i -> i.getArgument(0));
        when(userRoleRepository.saveAll(anyList())).thenAnswer(i -> i.getArgument(0));
        when(employeeRepository.save(any(Employee.class))).thenAnswer(i -> i.getArgument(0));

        employeeService.linkUser(1L, new LinkUserRequest(List.of("SALES_STAFF")), 9L);

        // Tái dùng đúng user cũ, không tạo mới; giữ nguyên username tự đặt
        assertSame(orphan, employee.getUser());
        assertEquals("kien.sales", employee.getUser().getUsername());
        assertEquals(UserStatus.ACTIVE, orphan.getStatus());
        verify(userRoleRepository).deleteAllByUser_Id(99L);
        verify(userRepository, never()).existsByUsername(any());
    }

    @Test
    void link_rejectsEmailBelongingToActiveUser() {
        User active = new User();
        active.setId(55L);
        active.setUsername("other");
        active.setStatus(UserStatus.ACTIVE);

        when(employeeRepository.findByIdForUpdate(1L)).thenReturn(Optional.of(employee));
        stubRoles();
        when(userRepository.findByEmail("nv-a@smallbiz.local")).thenReturn(Optional.of(active));

        AppException ex = assertThrows(AppException.class,
                () -> employeeService.linkUser(1L, new LinkUserRequest(List.of("SALES_STAFF")), 9L));
        assertEquals("EMAIL_ALREADY_EXISTS", ex.getCode());
        assertNull(employee.getUser());
    }

    @Test
    void link_rejectsEmailBelongingToLinkedInactiveUser() {
        User linked = new User();
        linked.setId(77L);
        linked.setUsername("NV-00001");
        linked.setStatus(UserStatus.INACTIVE);

        Employee other = new Employee();
        other.setId(2L);

        when(employeeRepository.findByIdForUpdate(1L)).thenReturn(Optional.of(employee));
        stubRoles();
        when(userRepository.findByEmail("nv-a@smallbiz.local")).thenReturn(Optional.of(linked));
        when(employeeRepository.findByUserId(77L)).thenReturn(Optional.of(other));

        AppException ex = assertThrows(AppException.class,
                () -> employeeService.linkUser(1L, new LinkUserRequest(List.of("SALES_STAFF")), 9L));
        assertEquals("EMAIL_ALREADY_EXISTS", ex.getCode());
        assertNull(employee.getUser());
    }

    @Test
    void fullCycle_linkUnlinkLink_reusesSameUser() {
        // Holder điều khiển kết quả findByEmail theo từng giai đoạn
        // (Mockito đánh giá argument eager nên không dùng thenReturn nối tiếp với object đổi sau)
        java.util.concurrent.atomic.AtomicReference<Optional<User>> emailLookup =
                new java.util.concurrent.atomic.AtomicReference<>(Optional.empty());

        // --- Lần 1: link mới ---
        when(employeeRepository.findByIdForUpdate(1L)).thenReturn(Optional.of(employee));
        when(userRepository.findByEmail("nv-a@smallbiz.local")).thenAnswer(i -> emailLookup.get());
        when(userRepository.existsByUsername("NV-00001")).thenReturn(false);
        stubRoles();
        when(passwordEncoder.encode(any())).thenReturn("ENC");
        when(userRepository.getReferenceById(9L)).thenReturn(new User());
        when(userRepository.save(any(User.class))).thenAnswer(i -> {
            User u = i.getArgument(0);
            if (u.getId() == null) {
                u.setId(99L);
            }
            return u;
        });
        when(userRoleRepository.saveAll(anyList())).thenAnswer(i -> i.getArgument(0));
        when(employeeRepository.save(any(Employee.class))).thenAnswer(i -> i.getArgument(0));
        when(employeeRepository.findByUserId(99L)).thenReturn(Optional.empty());

        employeeService.linkUser(1L, new LinkUserRequest(List.of("SALES_STAFF")), 9L);
        User firstUser = employee.getUser();
        assertEquals(99L, firstUser.getId());

        // --- unlink: gỡ link + INACTIVE + thu hồi token ---
        employeeService.unlinkUser(1L, 9L);
        assertNull(employee.getUser());
        assertEquals(UserStatus.INACTIVE, firstUser.getStatus());
        verify(jwtUtil).deleteAllRefreshTokens("NV-00001");

        // --- Lần 2: link lại phải tái dùng đúng user cũ (giờ là mồ côi INACTIVE) ---
        emailLookup.set(Optional.of(firstUser));
        employeeService.linkUser(1L, new LinkUserRequest(List.of("SALES_STAFF")), 9L);
        assertSame(firstUser, employee.getUser());
        assertEquals(UserStatus.ACTIVE, firstUser.getStatus());
        verify(userRoleRepository).deleteAllByUser_Id(99L);
    }
}
