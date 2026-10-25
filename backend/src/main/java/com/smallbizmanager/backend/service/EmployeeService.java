package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.security.SecureRandom;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.config.PayrollProperties;
import com.smallbizmanager.backend.constant.AttachmentEntityType;
import com.smallbizmanager.backend.dto.SendMailEvent;
import com.smallbizmanager.backend.dto.request.CreateEmployeeRequest;
import com.smallbizmanager.backend.dto.request.LinkUserRequest;
import com.smallbizmanager.backend.dto.request.UpdateEmployeeRequest;
import com.smallbizmanager.backend.dto.response.EmployeeResponse;
import com.smallbizmanager.backend.dto.response.LinkUserResponse;
import com.smallbizmanager.backend.entity.Attachment;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Role;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.UserRole;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.UserStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.RoleRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.UserRoleRepository;
import com.smallbizmanager.backend.util.CodeGenerator;
import com.smallbizmanager.backend.util.JwtUtil;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class EmployeeService {

    EmployeeRepository employeeRepository;
    AttachmentService attachmentService;
    CodeGenerator codeGenerator;
    UserRepository userRepository;
    RoleRepository roleRepository;
    UserRoleRepository userRoleRepository;
    PasswordEncoder passwordEncoder;
    ApplicationEventPublisher eventPublisher;
    JwtUtil jwtUtil;
    PayrollProperties payrollProperties;
    SalaryRuleService salaryRuleService;

    private static final String PASSWORD_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Set<String> STAFF_ASSIGNABLE_ROLES =
            Set.of("WAREHOUSE_STAFF", "SALES_STAFF", "ACCOUNTANT", "HR_STAFF");

    @Transactional(readOnly = true)
    public Page<EmployeeResponse> getEmployees(String search, String department,
            ContractType contractType, Boolean workingOnly, Pageable pageable) {
        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";
        String dept = (department == null || department.isBlank()) ? null : department.trim();

        Page<Employee> page = employeeRepository.searchEmployees(keyword, dept, contractType, workingOnly, pageable);

        List<Long> ids = page.map(Employee::getId).toList();
        Map<Long, String> contractKeys = attachmentService.primaryFileKeys(AttachmentEntityType.EMPLOYEE, ids);
        Map<Long, String> photoKeys = attachmentService.primaryFileKeys(AttachmentEntityType.EMPLOYEE_PHOTO, ids);

        return page.map(employee -> new EmployeeResponse(
                employee.getId(),
                employee.getCode(),
                employee.getFullName(),
                employee.getDob(),
                employee.getGender(),
                employee.getIdNumber(),
                employee.getAddress(),
                employee.getPhone(),
                employee.getEmail(),
                employee.getDepartment(),
                employee.getPosition(),
                employee.getContractType(),
                employee.getStartDate(),
                employee.getEndDate(),
                employee.getBaseSalary(),
                employee.getInsuranceNo(),
                employee.getInsuranceJoinDate(),
                employee.getPersonalTaxCode(),
                employee.getBankAccount(),
                employee.getDependentsCount(),
                employee.getInsuranceSalary(),
                attachmentUrl(contractKeys.get(employee.getId())),
                attachmentUrl(photoKeys.get(employee.getId())),
                employee.getUser() != null ? employee.getUser().getId() : null,
                employee.getUser() != null ? employee.getUser().getUsername() : null));
    }

    @Transactional
    public EmployeeResponse createEmployee(CreateEmployeeRequest request, Long uploaderId) {
        if (request.idNumber() != null && !request.idNumber().isBlank()
                && employeeRepository.existsByIdNumberAndIsDeletedFalse(request.idNumber())) {
            throw new AppException("ID_NUMBER_ALREADY_EXISTS", "Số CMND/CCCD đã được đăng ký cho nhân viên khác", HttpStatus.CONFLICT);
        }
        if (request.baseSalary().compareTo(minimumWage()) < 0) {
            throw new AppException("SALARY_BELOW_MINIMUM",
                    "Lương cơ bản thấp hơn mức lương tối thiểu vùng "
                            + payrollProperties.getRegion().name(),
                    HttpStatus.BAD_REQUEST);
        }

        String employeeCode = nextEmployeeCode();
        String email = request.email() == null ? null : request.email().trim();

        User newUser = null;
        List<Role> accountRoles = List.of();
        String rawPassword = null;
        if (request.createAccount()) {
            if (email == null || email.isBlank()) {
                throw new AppException("EMAIL_REQUIRED", "Tạo tài khoản thì email nhân viên không được để trống", HttpStatus.BAD_REQUEST);
            }
            if (userRepository.existsByEmail(email)) {
                throw new AppException("EMAIL_ALREADY_EXISTS", "Email đã tồn tại khi tạo tài khoản", HttpStatus.CONFLICT);
            }

            if (userRepository.existsByUsername(employeeCode)) {
                throw new AppException("ACCOUNT_ALREADY_EXISTS", "Mã nhân viên đã được dùng làm tài khoản, vui lòng thử lại", HttpStatus.CONFLICT);
            }

            accountRoles = resolveAccountRoles(request.roleCodes());

            rawPassword = generatePassword();
            newUser = new User();
            newUser.setFullName(request.fullName().trim());
            newUser.setUsername(employeeCode);
            newUser.setPassword(passwordEncoder.encode(rawPassword));
            newUser.setEmail(email);
            newUser.setPhone(request.phone());
            newUser.setStatus(UserStatus.ACTIVE);
            newUser.setCreatedBy(userRepository.getReferenceById(uploaderId));
        }

        Employee employee = new Employee();
        employee.setCode(employeeCode);
        employee.setFullName(request.fullName().trim());
        employee.setDob(request.dob());
        employee.setGender(request.gender());
        employee.setIdNumber(request.idNumber());
        employee.setAddress(request.address());
        employee.setPhone(request.phone());
        employee.setEmail(email);
        employee.setDepartment(request.department());
        employee.setPosition(request.position());
        employee.setStartDate(request.startDate());
        employee.setContractType(request.contractType());
        employee.setBaseSalary(request.baseSalary());
        employee.setInsuranceNo(request.insuranceNo());
        employee.setInsuranceJoinDate(request.insuranceJoinDate());
        employee.setPersonalTaxCode(request.personalTaxCode());
        employee.setBankAccount(request.bankAccount());
        employee.setDependentsCount(request.dependentsCount() == null ? 0 : request.dependentsCount());
        employee.setInsuranceSalary(request.insuranceSalary());

        Employee savedEmployee;
        try {
            if (newUser != null) {
                User savedUser = userRepository.save(newUser);
                List<UserRole> userRoles = accountRoles.stream()
                        .map(role -> {
                            UserRole userRole = new UserRole();
                            userRole.setUser(savedUser);
                            userRole.setRole(role);
                            return userRole;
                        })
                        .toList();
                userRoleRepository.saveAll(userRoles);
                employee.setUser(savedUser);
            }
            savedEmployee = employeeRepository.save(employee);
        } catch (DataIntegrityViolationException ex) {
            log.warn("Tạo NV kèm tài khoản bị trùng unique: {}", ex.getMessage());
            throw new AppException("ACCOUNT_ALREADY_EXISTS", "Tên đăng nhập hoặc email tài khoản đã tồn tại, vui lòng thử lại", HttpStatus.CONFLICT);
        }

        if (newUser != null) {
            String content = """
                    Xin chào %s,
                    Đây là thông tin tài khoản đăng nhập vào hệ thống của công ty.

                    Tài khoản đăng nhập: %s
                    Mật khẩu: %s

                    Sau khi đăng nhập vào hệ thống, bạn hãy thực hiện đổi mật khẩu vì an toàn bảo mật của bạn.

                    Cảm ơn bạn đã tham gia cùng chúng tôi!
                    Trân trọng!
                    """.formatted(
                    savedEmployee.getFullName(),
                    newUser.getUsername(),
                    rawPassword);

            eventPublisher.publishEvent(new SendMailEvent(
                    email,
                    "Thông báo về tài khoản sử dụng hệ thống",
                    content));
        }

        return new EmployeeResponse(
                savedEmployee.getId(),
                savedEmployee.getCode(),
                savedEmployee.getFullName(),
                savedEmployee.getDob(),
                savedEmployee.getGender(),
                savedEmployee.getIdNumber(),
                savedEmployee.getAddress(),
                savedEmployee.getPhone(),
                savedEmployee.getEmail(),
                savedEmployee.getDepartment(),
                savedEmployee.getPosition(),
                savedEmployee.getContractType(),
                savedEmployee.getStartDate(),
                savedEmployee.getEndDate(),
                savedEmployee.getBaseSalary(),
                savedEmployee.getInsuranceNo(),
                savedEmployee.getInsuranceJoinDate(),
                savedEmployee.getPersonalTaxCode(),
                savedEmployee.getBankAccount(),
                savedEmployee.getDependentsCount(),
                savedEmployee.getInsuranceSalary(),
                null,
                null,
                savedEmployee.getUser() != null ? savedEmployee.getUser().getId() : null,
                savedEmployee.getUser() != null ? savedEmployee.getUser().getUsername() : null);
    }

    private List<Role> resolveAccountRoles(List<String> roleCodes) {
        List<String> codes = (roleCodes == null ? List.<String>of() : roleCodes).stream()
                .filter(code -> code != null && !code.isBlank())
                .map(code -> code.trim().toUpperCase())
                .distinct()
                .toList();
        if (codes.isEmpty()) {
            throw new AppException("ROLE_REQUIRED", "Tạo tài khoản thì vai trò không được để trống", HttpStatus.BAD_REQUEST);
        }
        List<String> notAllowed = codes.stream()
                .filter(code -> !STAFF_ASSIGNABLE_ROLES.contains(code))
                .toList();
        if (!notAllowed.isEmpty()) {
            throw new AppException("ROLE_NOT_ALLOWED",
                    "Vai trò không được gán từ màn hình nhân sự: " + String.join(", ", notAllowed),
                    HttpStatus.FORBIDDEN);
        }
        List<Role> roles = roleRepository.findByCodeIn(codes);
        if (roles.size() != codes.size()) {
            List<String> notExists = codes.stream()
                    .filter(code -> roles.stream().noneMatch(role -> role.getCode().equals(code)))
                    .toList();
            throw new AppException("ROLE_NOT_FOUND", "Role không tồn tại: " + String.join(", ", notExists), HttpStatus.BAD_REQUEST);
        }
        return roles;
    }

    private String generatePassword() {
        StringBuilder sb = new StringBuilder(10);
        for (int i = 0; i < 10; i++) {
            sb.append(PASSWORD_CHARS.charAt(RANDOM.nextInt(PASSWORD_CHARS.length())));
        }
        return sb.toString();
    }

    private String attachmentUrl(String fileKey) {
        if (fileKey == null) {
            return null;
        }
        try {
            return attachmentService.presignedUrl(fileKey);
        } catch (Exception ex) {
            log.error("Không tạo được contractUrl cho fileKey={}: {}", fileKey, ex.getMessage());
            return null;
        }
    }

    // multipart: validate file trước -> tạo hồ sơ -> gắn hợp đồng/ảnh (cùng 1 transaction)
    @Transactional
    public EmployeeResponse createEmployee(CreateEmployeeRequest request, MultipartFile contractFile, MultipartFile photo, Long uploaderId) {
        boolean hasContract = contractFile != null && !contractFile.isEmpty();
        boolean hasPhoto = photo != null && !photo.isEmpty();
        if (hasContract) {
            attachmentService.validate(contractFile, false);
        }
        if (hasPhoto) {
            attachmentService.validate(photo, true);
        }

        EmployeeResponse result = createEmployee(request, uploaderId);
        if (hasContract) {
            result = replaceContract(result.id(), contractFile, uploaderId);
        }
        if (hasPhoto) {
            result = replacePhoto(result.id(), photo, uploaderId);
        }
        return result;
    }

    // multipart: ảnh thẻ mới thay ảnh cũ
    @Transactional
    public EmployeeResponse updateEmployee(Long id, UpdateEmployeeRequest request, MultipartFile photo, Long uploaderId) {
        boolean hasPhoto = photo != null && !photo.isEmpty();
        if (hasPhoto) {
            attachmentService.validate(photo, true);
        }

        EmployeeResponse result = updateEmployee(id, request);
        if (hasPhoto) {
            result = replacePhoto(id, photo, uploaderId);
        }
        return result;
    }

    public EmployeeResponse replaceContract(Long id, MultipartFile file, Long uploaderId) {
        Employee employee = employeeRepository.findById(id)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));

        if (Boolean.TRUE.equals(employee.getIsDeleted())) {
            throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
        }

        Attachment fresh = attachmentService.upload(file, AttachmentEntityType.EMPLOYEE, id, uploaderId, true, false);
        attachmentService.demoteOthers(AttachmentEntityType.EMPLOYEE, id, fresh.getId());

        return new EmployeeResponse(
                employee.getId(),
                employee.getCode(),
                employee.getFullName(),
                employee.getDob(),
                employee.getGender(),
                employee.getIdNumber(),
                employee.getAddress(),
                employee.getPhone(),
                employee.getEmail(),
                employee.getDepartment(),
                employee.getPosition(),
                employee.getContractType(),
                employee.getStartDate(),
                employee.getEndDate(),
                employee.getBaseSalary(),
                employee.getInsuranceNo(),
                employee.getInsuranceJoinDate(),
                employee.getPersonalTaxCode(),
                employee.getBankAccount(),
                employee.getDependentsCount(),
                employee.getInsuranceSalary(),
                attachmentUrl(fresh.getFileKey()),
                attachmentUrl(attachmentService.primaryFileKey(AttachmentEntityType.EMPLOYEE_PHOTO, id)),
                employee.getUser() != null ? employee.getUser().getId() : null,
                employee.getUser() != null ? employee.getUser().getUsername() : null);
    }


    @Transactional
    public EmployeeResponse replacePhoto(Long id, MultipartFile file, Long uploaderId) {
        Employee employee = employeeRepository.findById(id)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));

        if (Boolean.TRUE.equals(employee.getIsDeleted())) {
            throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
        }
        if (file == null || file.isEmpty()) {
            throw new AppException("FILE_REQUIRED", "Vui lòng chọn ảnh nhân viên", HttpStatus.BAD_REQUEST);
        }

        Attachment fresh = attachmentService.replaceSinglePhoto(
                AttachmentEntityType.EMPLOYEE_PHOTO, id, file, uploaderId);

        return new EmployeeResponse(
                employee.getId(),
                employee.getCode(),
                employee.getFullName(),
                employee.getDob(),
                employee.getGender(),
                employee.getIdNumber(),
                employee.getAddress(),
                employee.getPhone(),
                employee.getEmail(),
                employee.getDepartment(),
                employee.getPosition(),
                employee.getContractType(),
                employee.getStartDate(),
                employee.getEndDate(),
                employee.getBaseSalary(),
                employee.getInsuranceNo(),
                employee.getInsuranceJoinDate(),
                employee.getPersonalTaxCode(),
                employee.getBankAccount(),
                employee.getDependentsCount(),
                employee.getInsuranceSalary(),
                attachmentUrl(attachmentService.primaryFileKey(AttachmentEntityType.EMPLOYEE, id)),
                attachmentUrl(fresh.getFileKey()),
                employee.getUser() != null ? employee.getUser().getId() : null,
                employee.getUser() != null ? employee.getUser().getUsername() : null);
    }

    private String nextEmployeeCode() {
        return codeGenerator.nextCode("employee:seq", "NV-",
                employeeRepository::findMaxCodeNumber, employeeRepository::existsByCode);
    }

    @Transactional
    public void deleteEmployee(Long id, Long updaterId) {
        Employee employee = employeeRepository.findById(id)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));
        if (Boolean.TRUE.equals(employee.getIsDeleted())) {
            return;
        }

        User user = employee.getUser();
        if(user != null){
            user.setStatus(UserStatus.INACTIVE);
            user.setUpdatedAt(Instant.now());
            user.setUpdatedBy(userRepository.getReferenceById(updaterId));

            userRepository.save(user);

            // thu hồi token
            jwtUtil.deleteAllRefreshTokens(user.getUsername());
        }

        employee.setIsDeleted(true);
        employeeRepository.save(employee);
    }

    @Transactional
    public EmployeeResponse updateEmployee(Long id, UpdateEmployeeRequest request) {
        Employee employee = employeeRepository.findById(id)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));
        if (Boolean.TRUE.equals(employee.getIsDeleted())) {
            throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
        }

        if (request.fullName() != null && !request.fullName().isBlank()) {
            employee.setFullName(request.fullName().trim());
            if (employee.getUser() != null) {
                employee.getUser().setFullName(request.fullName().trim());
                userRepository.save(employee.getUser());
            }
        }
        if (request.dob() != null) {
            employee.setDob(request.dob());
        }
        if (request.gender() != null) {
            employee.setGender(request.gender());
        }
        if (request.idNumber() != null && !request.idNumber().isBlank()
                && !request.idNumber().equals(employee.getIdNumber())
                && employeeRepository.existsByIdNumberAndIsDeletedFalse(request.idNumber())) {
            throw new AppException("ID_NUMBER_ALREADY_EXISTS", "Số CMND/CCCD đã được đăng ký cho nhân viên khác", HttpStatus.CONFLICT);
        }
        if (request.idNumber() != null) {
            employee.setIdNumber(request.idNumber().isBlank() ? null : request.idNumber());
        }
        if (request.address() != null) {
            employee.setAddress(request.address().isBlank() ? null : request.address());
        }
        if (request.phone() != null) {
            String phone = request.phone().trim();
            String newPhone = phone.isBlank() ? null : phone;
            if (!Objects.equals(newPhone, employee.getPhone())) {
                employee.setPhone(newPhone);
                if (employee.getUser() != null) {
                    employee.getUser().setPhone(newPhone);
                    userRepository.save(employee.getUser());
                }
            }
        }
        if (request.email() != null) {
            String email = request.email().trim();
            String newEmail = email.isBlank() ? null : email;
            if (!Objects.equals(newEmail, employee.getEmail())) {
                User linkedUser = employee.getUser();
                if (linkedUser != null) {
                    // đổi email NV thì email tài khoản đi theo trong cùng transaction
                    if (newEmail == null) {
                        throw new AppException("EMAIL_REQUIRED", "Không thể xóa email khi nhân viên đã có tài khoản", HttpStatus.BAD_REQUEST);
                    }
                    userRepository.findByEmail(newEmail).ifPresent(conflict -> {
                        if (!conflict.getId().equals(linkedUser.getId())) {
                            throw new AppException("EMAIL_ALREADY_EXISTS", "Email đã tồn tại", HttpStatus.CONFLICT);
                        }
                    });
                    linkedUser.setEmail(newEmail);
                    userRepository.save(linkedUser);
                }
                employee.setEmail(newEmail);
            }
        }
        if (request.department() != null) {
            employee.setDepartment(request.department().isBlank() ? null : request.department());
        }
        if (request.position() != null) {
            employee.setPosition(request.position().isBlank() ? null : request.position());
        }
        if (request.startDate() != null) {
            employee.setStartDate(request.startDate());
        }
        if (request.endDate() != null) {
            employee.setEndDate(request.endDate());
        }

        if (employee.getEndDate() != null && employee.getEndDate().isBefore(employee.getStartDate())) {
            throw new AppException("INVALID_EMPLOYMENT_DATES", "Ngày nghỉ việc phải sau hoặc bằng ngày vào làm", HttpStatus.BAD_REQUEST);
        }
        
        if (request.contractType() != null) {
            employee.setContractType(request.contractType());
        }
        if (request.baseSalary() != null) {
            if (request.baseSalary().compareTo(minimumWage()) < 0) {
                throw new AppException("SALARY_BELOW_MINIMUM",
                        "Lương cơ bản thấp hơn mức lương tối thiểu vùng "
                                + payrollProperties.getRegion().name(),
                        HttpStatus.BAD_REQUEST);
            }
            employee.setBaseSalary(request.baseSalary());
        }
        if (request.insuranceNo() != null) {
            employee.setInsuranceNo(request.insuranceNo().isBlank() ? null : request.insuranceNo());
        }
        if (request.insuranceJoinDate() != null) {
            employee.setInsuranceJoinDate(request.insuranceJoinDate());
        }
        if (request.personalTaxCode() != null) {
            employee.setPersonalTaxCode(request.personalTaxCode().isBlank() ? null : request.personalTaxCode());
        }
        if (request.bankAccount() != null) {
            employee.setBankAccount(request.bankAccount().isBlank() ? null : request.bankAccount());
        }
        if (request.dependentsCount() != null) {
            employee.setDependentsCount(request.dependentsCount());
        }
        if (request.insuranceSalary() != null) {
            employee.setInsuranceSalary(request.insuranceSalary());
        }

        Employee savedEmployee = employeeRepository.save(employee);
        return new EmployeeResponse(
                savedEmployee.getId(),
                savedEmployee.getCode(),
                savedEmployee.getFullName(),
                savedEmployee.getDob(),
                savedEmployee.getGender(),
                savedEmployee.getIdNumber(),
                savedEmployee.getAddress(),
                savedEmployee.getPhone(),
                savedEmployee.getEmail(),
                savedEmployee.getDepartment(),
                savedEmployee.getPosition(),
                savedEmployee.getContractType(),
                savedEmployee.getStartDate(),
                savedEmployee.getEndDate(),
                savedEmployee.getBaseSalary(),
                savedEmployee.getInsuranceNo(),
                savedEmployee.getInsuranceJoinDate(),
                savedEmployee.getPersonalTaxCode(),
                savedEmployee.getBankAccount(),
                savedEmployee.getDependentsCount(),
                savedEmployee.getInsuranceSalary(),
                attachmentUrl(attachmentService.primaryFileKey(AttachmentEntityType.EMPLOYEE, savedEmployee.getId())),
                attachmentUrl(attachmentService.primaryFileKey(AttachmentEntityType.EMPLOYEE_PHOTO, savedEmployee.getId())),
                savedEmployee.getUser() != null ? savedEmployee.getUser().getId() : null,
                savedEmployee.getUser() != null ? savedEmployee.getUser().getUsername() : null);
    }

    @Transactional 
    public LinkUserResponse linkUser(Long employeeId, LinkUserRequest request, Long requesterId){
        Employee employee = employeeRepository.findByIdForUpdate(employeeId)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));

        if(Boolean.TRUE.equals(employee.getIsDeleted())){
            throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
        }

        if(employee.getUser() != null){
            throw new AppException("NOT_ALLOW", "Nhân viên đã có tài khoản", HttpStatus.BAD_REQUEST);
        }

        if (employee.getEmail() == null || employee.getEmail().isBlank()) {
                throw new AppException("EMAIL_REQUIRED", "Tạo tài khoản thì email nhân viên không được để trống", HttpStatus.BAD_REQUEST);
        }

        List<Role> accountRoles = resolveAccountRoles(request.roleCodes());
        String rawPassword = generatePassword();

        // email đã tồn tại: chỉ tái dùng khi là user INACTIVE + 0 có user trỏ tới
        User targetUser = userRepository.findByEmail(employee.getEmail())
                .map(candidate -> {
                    boolean reusable = candidate.getStatus() == UserStatus.INACTIVE
                            && employeeRepository.findByUserId(candidate.getId()).isEmpty();
                    if (!reusable) {
                        throw new AppException("EMAIL_ALREADY_EXISTS", "Email đã tồn tại khi tạo tài khoản", HttpStatus.CONFLICT);
                    }
                    return candidate;
                })
                .orElse(null);

        boolean reused = targetUser != null;
        if (!reused) {
            if (userRepository.existsByUsername(employee.getCode())) {
                throw new AppException("ACCOUNT_ALREADY_EXISTS", "Mã nhân viên đã được dùng làm tài khoản", HttpStatus.CONFLICT);
            }
            targetUser = new User();
            targetUser.setFullName(employee.getFullName().trim());
            targetUser.setUsername(employee.getCode());
            targetUser.setEmail(employee.getEmail());
            targetUser.setPhone(employee.getPhone());
            targetUser.setStatus(UserStatus.ACTIVE);
            targetUser.setCreatedBy(userRepository.getReferenceById(requesterId));
        } else {
            targetUser.setFullName(employee.getFullName().trim());
            targetUser.setPhone(employee.getPhone());
            targetUser.setStatus(UserStatus.ACTIVE);
            targetUser.setUpdatedBy(userRepository.getReferenceById(requesterId));
        }
        targetUser.setPassword(passwordEncoder.encode(rawPassword));

        try {
            User savedUser = userRepository.save(targetUser);
            if (reused) {
                // xóa role cũ rồi gán lại theo request hiện tại
                userRoleRepository.deleteAllByUser_Id(savedUser.getId());
                // flush để DELETE chạy trước INSERT, tránh vi phạm unique (user_id, role_id)
                userRoleRepository.flush();
            }
            List<UserRole> userRoles = accountRoles.stream()
                    .map(role -> {
                        UserRole userRole = new UserRole();
                        userRole.setUser(savedUser);
                        userRole.setRole(role);
                        return userRole;
                    })
                    .toList();
            userRoleRepository.saveAll(userRoles);

            employee.setUser(savedUser);
            employeeRepository.save(employee);
        } catch (DataIntegrityViolationException ex) {
            log.warn("Link tài khoản cho NV bị trùng unique: {}", ex.getMessage());
            throw new AppException("ACCOUNT_ALREADY_EXISTS", "Tên đăng nhập hoặc email tài khoản đã tồn tại, vui lòng thử lại", HttpStatus.CONFLICT);
        }

        String content = """
                Xin chào %s,
                Đây là thông tin tài khoản đăng nhập vào hệ thống của công ty.

                Tài khoản đăng nhập: %s
                Mật khẩu: %s

                Sau khi đăng nhập vào hệ thống, bạn hãy thực hiện đổi mật khẩu vì an toàn bảo mật của bạn.

                Cảm ơn bạn đã tham gia cùng chúng tôi!
                Trân trọng!
                """.formatted(
                employee.getFullName(),
                targetUser.getUsername(),
                rawPassword);

        eventPublisher.publishEvent(new SendMailEvent(
                employee.getEmail(),
                "Thông báo về tài khoản sử dụng hệ thống",
                content));

        return new LinkUserResponse(targetUser.getUsername(), reused);
    }

    // gỡ link tài khoản, dùng khi gán nhầm, 0 dùng để sa thải
    @Transactional
    public void unlinkUser(Long employeeId, Long requesterId) {
        Employee employee = employeeRepository.findByIdForUpdate(employeeId)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));

        if (Boolean.TRUE.equals(employee.getIsDeleted())) {
            throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
        }

        User user = employee.getUser();
        if (user == null) {
            throw new AppException("NOT_LINKED", "Nhân viên chưa có tài khoản để gỡ", HttpStatus.BAD_REQUEST);
        }

        employee.setUser(null);
        employeeRepository.save(employee);

        user.setStatus(UserStatus.INACTIVE);
        user.setUpdatedAt(Instant.now());
        user.setUpdatedBy(userRepository.getReferenceById(requesterId));
        userRepository.save(user);

        jwtUtil.deleteAllRefreshTokens(user.getUsername());
    }

    // Mức tối thiểu vùng: quy tắc trong DB (nếu có hiệu lực) ưu tiên hơn YAML.
    private BigDecimal minimumWage() {
        return salaryRuleService.minimumWage(payrollProperties.getRegion(), LocalDate.now(),
                payrollProperties.minimumWage());
    }
}
