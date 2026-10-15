package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.security.SecureRandom;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Comparator;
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

import com.smallbizmanager.backend.dto.SendMailEvent;
import com.smallbizmanager.backend.dto.request.CreateEmployeeRequest;
import com.smallbizmanager.backend.dto.request.LinkUserRequest;
import com.smallbizmanager.backend.dto.request.UpdateEmployeeRequest;
import com.smallbizmanager.backend.dto.response.EmployeeResponse;
import com.smallbizmanager.backend.entity.Attachment;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Role;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.UserRole;
import com.smallbizmanager.backend.entity.WorkShift;
import com.smallbizmanager.backend.enums.CoefficientBase;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.EducationLevel;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.Region;
import com.smallbizmanager.backend.enums.UserStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.RoleRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.UserRoleRepository;
import com.smallbizmanager.backend.repository.WorkShiftRepository;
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
    WorkShiftRepository workShiftRepository;
    AttachmentService attachmentService;
    CodeGenerator codeGenerator;
    UserRepository userRepository;
    RoleRepository roleRepository;
    SalaryRuleRepository salaryRuleRepository;
    UserRoleRepository userRoleRepository;
    PasswordEncoder passwordEncoder;
    ApplicationEventPublisher eventPublisher;
    JwtUtil jwtUtil;

    // Lương tối thiểu vùng I–IV từ 01/01/2026 (NĐ 293/2025), dùng khi DB chưa seed
    private static final Map<Region, BigDecimal> FALLBACK_MIN_WAGES = Map.of(
            Region.VUNG_I, new BigDecimal("5310000"),
            Region.VUNG_II, new BigDecimal("4730000"),
            Region.VUNG_III, new BigDecimal("4140000"),
            Region.VUNG_IV, new BigDecimal("3700000"));

    // Lương tối thiểu giờ I–IV từ 01/01/2026 (NĐ 293/2025), dùng khi DB chưa seed
    private static final Map<Region, BigDecimal> FALLBACK_MIN_WAGE_HOURS = Map.of(
            Region.VUNG_I, new BigDecimal("25500"),
            Region.VUNG_II, new BigDecimal("22700"),
            Region.VUNG_III, new BigDecimal("20000"),
            Region.VUNG_IV, new BigDecimal("17800"));

    private static final String PASSWORD_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Set<String> STAFF_ASSIGNABLE_ROLES = Set.of("WAREHOUSE_STAFF", "SALES_STAFF", "ACCOUNTANT");

    @Transactional(readOnly = true)
    public Page<EmployeeResponse> getEmployees(String search, String department,
            ContractType contractType, Boolean workingOnly, Pageable pageable) {
        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";
        String dept = (department == null || department.isBlank()) ? null : department.trim();

        Page<Employee> page = employeeRepository.searchEmployees(keyword, dept, contractType, workingOnly, pageable);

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
                employee.getRegion(),
                employee.getResident(),
                employee.getPayBasis(),
                employee.getPayRate(),
                employee.getOfficialSalary(),
                employee.getStartDate(),
                employee.getEndDate(),
                employee.getBaseSalary(),
                employee.getInsuranceNo(),
                employee.getPersonalTaxCode(),
                employee.getBankAccount(),
                employee.getDependents(),
                shiftIdOf(employee),
                shiftNameOf(employee),
                null,
                employee.getEducationLevel(),
                employee.getManager(),
                employee.getSpecialOt(),
                employee.getCommissionRate(),
                employee.getRevenueTarget(),
                employee.getInsurableAllowance(),
                employee.getSalaryCoefficient(),
                employee.getCoefficientBase()));
    }

    @Transactional 
    public EmployeeResponse createEmployee(CreateEmployeeRequest request, MultipartFile contractFile, Long uploaderId) {
        if (request.idNumber() != null && !request.idNumber().isBlank()
                && employeeRepository.existsByIdNumberAndIsDeletedFalse(request.idNumber())) {
            throw new AppException("ID_NUMBER_ALREADY_EXISTS", "Số CMND/CCCD đã được đăng ký cho nhân viên khác", HttpStatus.CONFLICT);
        }
        PayBasis payBasis = request.payBasis() == null ? PayBasis.MONTHLY : request.payBasis();
        if (!PayBasis.COEFFICIENT.equals(payBasis)) {
            // Lương hệ số kiểm sàn trên lương tháng quy đổi (trong requireValidPayRate),
            // lương cơ bản chỉ làm căn cứ đóng BH nên không bắt sàn ở đây
            requireAboveMinWage(request.region(), request.baseSalary());
        }
        requireValidPayRate(payBasis, request.payRate(), request.region(), request.commissionRate(),
                request.revenueTarget(), request.salaryCoefficient(), request.coefficientBase());
        requireProbationWage(request.contractType(), payBasis, request.baseSalary(),
                request.salaryCoefficient(), request.coefficientBase(), request.region(),
                request.officialSalary());
        requireProbationDuration(request.contractType(), request.startDate(), request.endDate(),
                request.educationLevel(), request.manager());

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
        employee.setDepartment(blankToNull(request.department()));
        employee.setPosition(request.position());
        employee.setStartDate(request.startDate());
        employee.setEndDate(request.endDate());
        if (request.endDate() != null && request.endDate().isBefore(request.startDate())) {
            throw new AppException("INVALID_EMPLOYMENT_DATES", "Ngày nghỉ việc phải sau hoặc bằng ngày vào làm", HttpStatus.BAD_REQUEST);
        }
        employee.setContractType(request.contractType());
        employee.setRegion(request.region() == null ? Region.VUNG_I : request.region());
        employee.setResident(request.resident() == null ? true : request.resident());
        employee.setPayBasis(payBasis);
        employee.setPayRate(request.payRate());
        employee.setOfficialSalary(request.officialSalary());
        employee.setEducationLevel(request.educationLevel());
        employee.setManager(request.manager() == null ? false : request.manager());
        employee.setSpecialOt(request.specialOt() == null ? false : request.specialOt());
        employee.setCommissionRate(request.commissionRate());
        employee.setRevenueTarget(request.revenueTarget());
        employee.setSalaryCoefficient(request.salaryCoefficient());
        employee.setCoefficientBase(request.coefficientBase());
        employee.setInsurableAllowance(request.insurableAllowance());
        requireNonNegativeAllowance(request.insurableAllowance());
        employee.setBaseSalary(request.baseSalary());
        employee.setInsuranceNo(request.insuranceNo());
        employee.setInsuranceJoinDate(request.insuranceJoinDate());
        employee.setPersonalTaxCode(request.personalTaxCode());
        employee.setBankAccount(request.bankAccount());
        employee.setDependents(request.dependents() == null ? 0 : request.dependents());
        // Phép năm vào giữa năm tính theo tỉ lệ tháng còn lại trong năm (Đ113 BLLĐ)
        employee.setLeaveBalance(BigDecimal.valueOf(proRataLeave(request.startDate())));
        if (request.shiftId() != null && request.shiftId() > 0) {
            employee.setShift(getShift(request.shiftId()));
        }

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

        Attachment contract = null;
        if (contractFile != null && !contractFile.isEmpty()) {
            try {
                contract = attachmentService.upload(contractFile, "EMPLOYEE", savedEmployee.getId(), uploaderId);
            } catch (Exception ex) {
                // hồ sơ đã tạo xong, upload lỗi thì bổ sung sau bằng API thay hợp đồng
                log.error("Upload hợp đồng cho nhân viên {} thất bại: {}", savedEmployee.getCode(), ex.getMessage());
            }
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
                savedEmployee.getRegion(),
                savedEmployee.getResident(),
                savedEmployee.getPayBasis(),
                savedEmployee.getPayRate(),
                savedEmployee.getOfficialSalary(),
                savedEmployee.getStartDate(),
                savedEmployee.getEndDate(),
                savedEmployee.getBaseSalary(),
                savedEmployee.getInsuranceNo(),
                savedEmployee.getPersonalTaxCode(),
                savedEmployee.getBankAccount(),
                savedEmployee.getDependents(),
                shiftIdOf(savedEmployee),
                shiftNameOf(savedEmployee),
                contractUrl(contract != null ? contract.getFileKey() : null),
                savedEmployee.getEducationLevel(),
                savedEmployee.getManager(),
                savedEmployee.getSpecialOt(),
                savedEmployee.getCommissionRate(),
                savedEmployee.getRevenueTarget(),
                savedEmployee.getInsurableAllowance(),
                savedEmployee.getSalaryCoefficient(),
                savedEmployee.getCoefficientBase());
    }

    private WorkShift getShift(Long shiftId) {
        return workShiftRepository.findById(shiftId)
                .orElseThrow(() -> new AppException("SHIFT_NOT_FOUND", "Không tìm thấy ca làm việc",
                        HttpStatus.NOT_FOUND));
    }

    private Long shiftIdOf(Employee employee) {
        return employee.getShift() == null ? null : employee.getShift().getId();
    }

    private String shiftNameOf(Employee employee) {
        return employee.getShift() == null ? null : employee.getShift().getName();
    }

    // Lương tối thiểu vùng hiệu lực tại ngày tra (quy tắc CALC.MIN_WAGE_<VÙNG>)
    BigDecimal minWageOf(Region region, LocalDate at) {
        Region r = region == null ? Region.VUNG_I : region;
        return salaryRuleRepository.findAll().stream()
                .filter(rule -> "CALC".equals(rule.getRuleType())
                        && ("MIN_WAGE_" + r.name()).equals(rule.getRuleKey())
                        && !rule.getEffectiveFrom().isAfter(at)
                        && (rule.getEffectiveTo() == null || !rule.getEffectiveTo().isBefore(at)))
                .max(Comparator.comparing(SalaryRule::getEffectiveFrom))
                .map(SalaryRule::getRuleValue)
                .orElse(FALLBACK_MIN_WAGES.get(r));
    }

    // Lương cơ sở nhà nước hiệu lực tại ngày tra (mốc tính lương hệ số)
    BigDecimal stateBaseSalaryOf(LocalDate at) {
        LocalDate ref = at == null ? LocalDate.now() : at;
        return salaryRuleRepository.findAll().stream()
                .filter(rule -> "CALC".equals(rule.getRuleType())
                        && "STATE_BASE_SALARY".equals(rule.getRuleKey())
                        && !rule.getEffectiveFrom().isAfter(ref)
                        && (rule.getEffectiveTo() == null || !rule.getEffectiveTo().isBefore(ref)))
                .max(Comparator.comparing(SalaryRule::getEffectiveFrom))
                .map(SalaryRule::getRuleValue)
                .orElseGet(() -> ref.isBefore(LocalDate.of(2026, 7, 1))
                        ? new BigDecimal("2340000") : new BigDecimal("2530000"));
    }

    // Lương tháng quy đổi của hệ số = hệ số × mốc (lương cơ sở hoặc tối thiểu vùng)
    BigDecimal coefficientMonthly(BigDecimal coefficient, CoefficientBase base,
            Region region, LocalDate at) {
        BigDecimal ref = CoefficientBase.REGION_MIN.equals(base)
                ? minWageOf(region, at) : stateBaseSalaryOf(at);
        return (coefficient == null ? BigDecimal.ZERO : coefficient).multiply(ref);
    }

    private void requireAboveMinWage(Region region, BigDecimal baseSalary) {
        BigDecimal floor = minWageOf(region, LocalDate.now());
        if (baseSalary.compareTo(floor) < 0) {
            throw new AppException("SALARY_BELOW_MINIMUM",
                    "Lương cơ bản thấp hơn lương tối thiểu %s (%sđ)".formatted(
                            region == null ? Region.VUNG_I : region, floor.toPlainString()),
                    HttpStatus.BAD_REQUEST);
        }
    }

    // Lương thử việc tối thiểu 85% lương chính thức của công việc (Đ26 BLLĐ);
    // chưa nhập lương chính thức thì bỏ qua (cảnh báo khi tính lương nếu vi phạm)
    // Phép năm vào giữa năm tính theo tỉ lệ tháng còn lại trong năm (Đ113 BLLĐ):
    // tháng vào làm tính tròn 1 ngày phép
    static int proRataLeave(LocalDate startDate) {
        if (startDate == null) {
            return 12;
        }
        return Math.min(12, Math.max(1, 13 - startDate.getMonthValue()));
    }

    // Phòng ban chuẩn hóa (trim, rỗng thành null) để khớp phân bổ chi phí và
    // bảng hạch toán gom đúng dòng
    private static String blankToNull(String value) {
        return value == null || value.isBlank() ? null : value.trim();
    }

    private void requireNonNegativeAllowance(BigDecimal insurableAllowance) {        if (insurableAllowance != null && insurableAllowance.signum() < 0) {
            throw new AppException("INVALID_ALLOWANCE",
                    "Phụ cấp đóng bảo hiểm không được âm", HttpStatus.BAD_REQUEST);
        }
    }

    private void requireProbationWage(ContractType contractType, PayBasis payBasis, BigDecimal baseSalary,
            BigDecimal salaryCoefficient, CoefficientBase coefficientBase, Region region,
            BigDecimal officialSalary) {
        if (!ContractType.PROBATION.equals(contractType) || officialSalary == null) {
            return;
        }
        // Lương hệ số đối chiếu bằng lương tháng quy đổi (hệ số × mốc), các hình thức
        // khác đối chiếu lương hợp đồng — lương BH của hệ số không phản ánh lương thực
        BigDecimal effective = PayBasis.COEFFICIENT.equals(
                payBasis == null ? PayBasis.MONTHLY : payBasis)
                        ? coefficientMonthly(salaryCoefficient, coefficientBase, region, LocalDate.now())
                        : baseSalary;
        if (effective.multiply(BigDecimal.valueOf(100))
                .compareTo(officialSalary.multiply(BigDecimal.valueOf(85))) < 0) {
            throw new AppException("PROBATION_WAGE_TOO_LOW",
                    "Lương thử việc phải ít nhất bằng 85% lương chính thức", HttpStatus.BAD_REQUEST);
        }
    }

    // Lương tối thiểu giờ theo vùng hiệu lực tại ngày tra (quy tắc CALC.MIN_WAGE_HOUR_<VÙNG>)
    BigDecimal minWageHourOf(Region region, LocalDate at) {
        Region r = region == null ? Region.VUNG_I : region;
        return salaryRuleRepository.findAll().stream()
                .filter(rule -> "CALC".equals(rule.getRuleType())
                        && ("MIN_WAGE_HOUR_" + r.name()).equals(rule.getRuleKey())
                        && !rule.getEffectiveFrom().isAfter(at)
                        && (rule.getEffectiveTo() == null || !rule.getEffectiveTo().isBefore(at)))
                .max(Comparator.comparing(SalaryRule::getEffectiveFrom))
                .map(SalaryRule::getRuleValue)
                .orElseGet(() -> at.isBefore(LocalDate.of(2026, 1, 1))
                        ? oldMinWageHour(r) : FALLBACK_MIN_WAGE_HOURS.get(r));
    }

    private static BigDecimal oldMinWageHour(Region region) {
        return switch (region) {
            case VUNG_I -> new BigDecimal("23800");
            case VUNG_II -> new BigDecimal("21200");
            case VUNG_III -> new BigDecimal("18600");
            case VUNG_IV -> new BigDecimal("16600");
        };
    }

    // Đơn giá bắt buộc + đạt sàn khi trả theo giờ/ngày/khoán (NĐ 293 Đ4):
    // giờ đối chiếu tối thiểu giờ, ngày đối chiếu tối thiểu tháng quy ra ngày (÷ 26),
    // khoán đối chiếu tối thiểu tháng; doanh thu kiểm tra tỉ lệ hoa hồng 0–100;
    // hệ số kiểm tra hệ số dương + lương quy đổi đạt sàn tối thiểu vùng
    private void requireValidPayRate(PayBasis payBasis, BigDecimal payRate, Region region,
            BigDecimal commissionRate, BigDecimal revenueTarget,
            BigDecimal salaryCoefficient, CoefficientBase coefficientBase) {
        PayBasis basis = payBasis == null ? PayBasis.MONTHLY : payBasis;
        if (basis == PayBasis.HOURLY || basis == PayBasis.DAILY) {
            if (payRate == null) {
                throw new AppException("PAY_RATE_REQUIRED",
                        "Trả lương theo %s thì đơn giá không được để trống"
                                .formatted(basis == PayBasis.HOURLY ? "giờ" : "ngày"),
                        HttpStatus.BAD_REQUEST);
            }
            // Sàn ngày = tối thiểu tháng ÷ ngày công chuẩn NHỎ NHẤT trong năm (24 —
            // tháng 28 ngày nghỉ 1 ngày/tuần): chặn kín mọi tháng thay vì ÷ 26 cố định
            // (÷ 26 lọt sàn vào tháng ngắn), tháng dài chỉ chặn thừa không trả thừa
            BigDecimal floor = basis == PayBasis.HOURLY
                    ? minWageHourOf(region, LocalDate.now())
                    : minWageOf(region, LocalDate.now())
                            .divide(BigDecimal.valueOf(24), 10, RoundingMode.HALF_UP);
            if (payRate.compareTo(floor) < 0) {
                throw new AppException("PAY_RATE_BELOW_MINIMUM",
                        "Đơn giá theo %s thấp hơn mức tối thiểu (%sđ)".formatted(
                                basis == PayBasis.HOURLY ? "giờ" : "ngày", floor.toPlainString()),
                        HttpStatus.BAD_REQUEST);
            }
        }
        if (basis == PayBasis.CONTRACT) {
            // Mức khoán không thấp hơn lương tối thiểu tháng (quy đổi theo Đ4 NĐ 293)
            if (payRate == null) {
                throw new AppException("PAY_RATE_REQUIRED",
                        "Trả lương khoán thì mức khoán không được để trống", HttpStatus.BAD_REQUEST);
            }
            BigDecimal floor = minWageOf(region, LocalDate.now());
            if (payRate.compareTo(floor) < 0) {
                throw new AppException("PAY_RATE_BELOW_MINIMUM",
                        "Mức khoán thấp hơn lương tối thiểu tháng (%sđ)".formatted(floor.toPlainString()),
                        HttpStatus.BAD_REQUEST);
            }
        }
        if (basis == PayBasis.COEFFICIENT) {
            // Hệ số dương + mốc tính (mặc định lương cơ sở); lương tháng quy đổi
            // không thấp hơn lương tối thiểu vùng
            if (payRate != null) {
                throw new AppException("PAY_RATE_NOT_ALLOWED",
                        "Lương hệ số dùng hệ số lương, không dùng đơn giá", HttpStatus.BAD_REQUEST);
            }
            if (salaryCoefficient == null || salaryCoefficient.signum() <= 0) {
                throw new AppException("COEFFICIENT_REQUIRED",
                        "Trả lương hệ số thì hệ số lương phải lớn hơn 0", HttpStatus.BAD_REQUEST);
            }
            BigDecimal monthly = coefficientMonthly(
                    salaryCoefficient, coefficientBase, region, LocalDate.now());
            BigDecimal floor = minWageOf(region, LocalDate.now());
            if (monthly.compareTo(floor) < 0) {
                throw new AppException("COEFFICIENT_BELOW_MINIMUM",
                        "Lương hệ số quy đổi (%sđ) thấp hơn lương tối thiểu vùng (%sđ)".formatted(
                                monthly.stripTrailingZeros().toPlainString(),
                                floor.toPlainString()),
                        HttpStatus.BAD_REQUEST);
            }
        }
        if (basis == PayBasis.REVENUE) {
            if (commissionRate == null) {
                throw new AppException("COMMISSION_REQUIRED",
                        "Trả lương theo doanh thu thì tỉ lệ hoa hồng không được để trống",
                        HttpStatus.BAD_REQUEST);
            }
            if (commissionRate.signum() < 0 || commissionRate.compareTo(BigDecimal.valueOf(100)) > 0) {
                throw new AppException("INVALID_COMMISSION_RATE",
                        "Tỉ lệ hoa hồng phải nằm trong khoảng 0–100%", HttpStatus.BAD_REQUEST);
            }
            // Có hoa hồng mà không đặt chỉ tiêu thì mọi đồng doanh số đều thành
            // "vượt" (trả thừa); khoán 100% thật thì đặt chỉ tiêu = 0 tường minh
            if (revenueTarget == null) {
                throw new AppException("REVENUE_TARGET_REQUIRED",
                        "Có hoa hồng thì chỉ tiêu doanh thu không được để trống (khoán 100% thì đặt 0)",
                        HttpStatus.BAD_REQUEST);
            }
            if (revenueTarget.signum() < 0) {
                throw new AppException("INVALID_REVENUE_TARGET",
                        "Chỉ tiêu doanh thu không được âm", HttpStatus.BAD_REQUEST);
            }
        }
    }

    // Thời gian thử việc tối đa (Đ25 BLLĐ): quản lý 180 ngày; CĐ trở lên 60 ngày;
    // trung cấp/công nhân kỹ thuật 30 ngày; việc khác 6 ngày
    static int maxProbationDays(EducationLevel level, boolean manager) {
        if (manager) {
            return 180;
        }
        if (level == null) {
            return 6;
        }
        return switch (level) {
            case UNIVERSITY, COLLEGE -> 60;
            case VOCATIONAL -> 30;
            case OTHER -> 6;
        };
    }

    private void requireProbationDuration(ContractType contractType, LocalDate startDate, LocalDate endDate,
            EducationLevel level, Boolean manager) {
        if (!ContractType.PROBATION.equals(contractType) || startDate == null || endDate == null) {
            return;
        }
        long days = java.time.temporal.ChronoUnit.DAYS.between(startDate, endDate) + 1;
        int max = maxProbationDays(level, Boolean.TRUE.equals(manager));
        if (days > max) {
            throw new AppException("PROBATION_TOO_LONG",
                    "Thời gian thử việc tối đa %d ngày theo trình độ, hợp đồng này kéo dài %d ngày"
                            .formatted(max, days),
                    HttpStatus.BAD_REQUEST);
        }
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

    private String contractUrl(String fileKey) {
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

    public EmployeeResponse replaceContract(Long id, MultipartFile file, Long uploaderId) {
        Employee employee = employeeRepository.findById(id)
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND));

        if (Boolean.TRUE.equals(employee.getIsDeleted())) {
            throw new AppException("EMPLOYEE_NOT_FOUND", "Không tìm thấy nhân viên", HttpStatus.NOT_FOUND);
        }

        Attachment fresh = attachmentService.upload(file, "EMPLOYEE", id, uploaderId);
        attachmentService.demoteOthers("EMPLOYEE", id, fresh.getId());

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
                employee.getRegion(),
                employee.getResident(),
                employee.getPayBasis(),
                employee.getPayRate(),
                employee.getOfficialSalary(),
                employee.getStartDate(),
                employee.getEndDate(),
                employee.getBaseSalary(),
                employee.getInsuranceNo(),
                employee.getPersonalTaxCode(),
                employee.getBankAccount(),
                employee.getDependents(),
                shiftIdOf(employee),
                shiftNameOf(employee),
                contractUrl(fresh.getFileKey()),
                employee.getEducationLevel(),
                employee.getManager(),
                employee.getSpecialOt(),
                employee.getCommissionRate(),
                employee.getRevenueTarget(),
                employee.getInsurableAllowance(),
                employee.getSalaryCoefficient(),
                employee.getCoefficientBase());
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
            employee.setDepartment(blankToNull(request.department()));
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
        if (request.region() != null) {
            employee.setRegion(request.region());
        }
        if (request.resident() != null) {
            employee.setResident(request.resident());
        }
        if (request.payBasis() != null) {
            employee.setPayBasis(request.payBasis());
        }
        if (request.payRate() != null) {
            employee.setPayRate(request.payRate());
        }
        if (request.commissionRate() != null) {
            employee.setCommissionRate(request.commissionRate());
        }
        if (request.revenueTarget() != null) {
            employee.setRevenueTarget(request.revenueTarget());
        }
        if (request.salaryCoefficient() != null) {
            employee.setSalaryCoefficient(request.salaryCoefficient());
        }
        if (request.coefficientBase() != null) {
            employee.setCoefficientBase(request.coefficientBase());
        }
        if (request.insurableAllowance() != null) {
            requireNonNegativeAllowance(request.insurableAllowance());
            employee.setInsurableAllowance(request.insurableAllowance());
        }
        if (request.educationLevel() != null) {
            employee.setEducationLevel(request.educationLevel());
        }
        if (request.manager() != null) {
            employee.setManager(request.manager());
        }
        if (request.specialOt() != null) {
            employee.setSpecialOt(request.specialOt());
        }
        requireValidPayRate(employee.getPayBasis(), employee.getPayRate(), employee.getRegion(),
                employee.getCommissionRate(), employee.getRevenueTarget(),
                employee.getSalaryCoefficient(),
                employee.getCoefficientBase());
        if (request.baseSalary() != null) {
            if (!PayBasis.COEFFICIENT.equals(employee.getPayBasis())) {
                requireAboveMinWage(employee.getRegion(), request.baseSalary());
            }
            employee.setBaseSalary(request.baseSalary());
        }
        if (request.officialSalary() != null) {
            employee.setOfficialSalary(request.officialSalary());
        }
        if (request.contractType() != null || request.baseSalary() != null || request.officialSalary() != null) {
            requireProbationWage(employee.getContractType(), employee.getPayBasis(),
                    employee.getBaseSalary(), employee.getSalaryCoefficient(),
                    employee.getCoefficientBase(), employee.getRegion(), employee.getOfficialSalary());
        }
        requireProbationDuration(employee.getContractType(), employee.getStartDate(), employee.getEndDate(),
                employee.getEducationLevel(), employee.getManager());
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
        if (request.shiftId() != null) {
            employee.setShift(request.shiftId() > 0 ? getShift(request.shiftId()) : null);
        }
        if (request.dependents() != null) {
            employee.setDependents(request.dependents());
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
                savedEmployee.getRegion(),
                savedEmployee.getResident(),
                savedEmployee.getPayBasis(),
                savedEmployee.getPayRate(),
                savedEmployee.getOfficialSalary(),
                savedEmployee.getStartDate(),
                savedEmployee.getEndDate(),
                savedEmployee.getBaseSalary(),
                savedEmployee.getInsuranceNo(),
                savedEmployee.getPersonalTaxCode(),
                savedEmployee.getBankAccount(),
                savedEmployee.getDependents(),
                shiftIdOf(savedEmployee),
                shiftNameOf(savedEmployee),
                contractUrl(attachmentService.primaryFileKey("EMPLOYEE", savedEmployee.getId())),
                savedEmployee.getEducationLevel(),
                savedEmployee.getManager(),
                savedEmployee.getSpecialOt(),
                savedEmployee.getCommissionRate(),
                savedEmployee.getRevenueTarget(),
                savedEmployee.getInsurableAllowance(),
                savedEmployee.getSalaryCoefficient(),
                savedEmployee.getCoefficientBase());
    }

    @Transactional 
    public void linkUser(Long employeeId, LinkUserRequest request, Long requesterId){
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
}
