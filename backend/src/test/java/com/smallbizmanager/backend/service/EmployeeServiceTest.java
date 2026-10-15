package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.security.crypto.password.PasswordEncoder;

import com.smallbizmanager.backend.dto.request.CreateEmployeeRequest;
import com.smallbizmanager.backend.dto.request.UpdateEmployeeRequest;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.CoefficientBase;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.EducationLevel;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.Region;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.RoleRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.UserRoleRepository;
import com.smallbizmanager.backend.repository.WorkShiftRepository;
import com.smallbizmanager.backend.util.CodeGenerator;
import com.smallbizmanager.backend.util.JwtUtil;

@ExtendWith(MockitoExtension.class)
class EmployeeServiceTest {

    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    WorkShiftRepository workShiftRepository;
    @Mock
    AttachmentService attachmentService;
    @Mock
    CodeGenerator codeGenerator;
    @Mock
    UserRepository userRepository;
    @Mock
    RoleRepository roleRepository;
    @Mock
    SalaryRuleRepository salaryRuleRepository;
    @Mock
    UserRoleRepository userRoleRepository;
    @Mock
    PasswordEncoder passwordEncoder;
    @Mock
    ApplicationEventPublisher eventPublisher;
    @Mock
    JwtUtil jwtUtil;

    @InjectMocks
    EmployeeService employeeService;

    private static CreateEmployeeRequest request(PayBasis payBasis, String payRate) {
        return new CreateEmployeeRequest(
                "Nguyen Van Gio", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), null, ContractType.FIXED_TERM, Region.VUNG_I, null,
                payBasis, payRate == null ? null : new BigDecimal(payRate), null,
                new BigDecimal("6000000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, null, null);
    }

    private static CreateEmployeeRequest probationRequest(String base, String official) {
        return new CreateEmployeeRequest(
                "Nguyen Van Thu Viec", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), null, ContractType.PROBATION, Region.VUNG_I, null,
                PayBasis.MONTHLY, null, official == null ? null : new BigDecimal(official),
                new BigDecimal(base), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, null, null);
    }

    @Test
    void create_HourlyBelowFloorRejected() {
        // Đơn giá giờ 20.000đ dưới sàn vùng I (25.500đ) → chặn
        // (validation chạy trước khi sinh mã NV nên không cần stub codeGenerator)
        when(salaryRuleRepository.findAll()).thenReturn(List.of());

        assertThatThrownBy(() -> employeeService.createEmployee(request(PayBasis.HOURLY, "20000"), null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAY_RATE_BELOW_MINIMUM"));
    }

    @Test
    void create_HourlyMissingRateRejected() {
        when(salaryRuleRepository.findAll()).thenReturn(List.of());

        assertThatThrownBy(() -> employeeService.createEmployee(request(PayBasis.HOURLY, null), null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAY_RATE_REQUIRED"));
    }

    @Test
    void create_MidYearStarterProRataLeave() {        // Vào tháng 9: phép năm tỉ lệ 4 ngày (Đ113)
        CreateEmployeeRequest req = new CreateEmployeeRequest(
                "Nguyen Van Giua Nam", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 9, 15), null, ContractType.FIXED_TERM, Region.VUNG_I, null,
                PayBasis.MONTHLY, null, null,
                new BigDecimal("6000000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, null, null);
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        when(codeGenerator.nextCode(eq("employee:seq"), eq("NV-"), any(), any())).thenReturn("NV-00001");
        when(employeeRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        employeeService.createEmployee(req, null, 1L);

        ArgumentCaptor<Employee> cap =
                ArgumentCaptor.forClass(Employee.class);
        verify(employeeRepository).save(cap.capture());
        assertThat(cap.getValue().getLeaveBalance()).isEqualByComparingTo(new BigDecimal("4"));
    }

    @Test
    void create_HourlyAboveFloorAccepted() {        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        when(codeGenerator.nextCode(eq("employee:seq"), eq("NV-"), any(), any())).thenReturn("NV-00001");
        when(employeeRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var response = employeeService.createEmployee(request(PayBasis.HOURLY, "30000"), null, 1L);

        assertThat(response.payBasis()).isEqualTo(PayBasis.HOURLY);
        assertThat(response.payRate()).isEqualByComparingTo(new BigDecimal("30000"));
        assertThat(response.resident()).isTrue();
    }

    @Test
    void create_ProbationBelow85PercentRejected() {
        // Thử việc 8tr trên lương chính thức 10tr (80% < 85%) → chặn (Đ26 BLLĐ)
        when(salaryRuleRepository.findAll()).thenReturn(List.of());

        assertThatThrownBy(() -> employeeService.createEmployee(probationRequest("8000000", "10000000"), null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PROBATION_WAGE_TOO_LOW"));
    }

    @Test
    void create_ProbationAt85PercentAccepted() {
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        when(codeGenerator.nextCode(eq("employee:seq"), eq("NV-"), any(), any())).thenReturn("NV-00001");
        when(employeeRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var response = employeeService.createEmployee(probationRequest("8500000", "10000000"), null, 1L);

        assertThat(response.officialSalary()).isEqualByComparingTo(new BigDecimal("10000000"));
    }

    @Test
    void create_ProbationTooLongRejected() {
        // Thử việc 01/01–31/03 (90 ngày) với trình độ OTHER (tối đa 6) → chặn ngay khi tạo (Đ25)
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        var req = new CreateEmployeeRequest(
                "Nguyen Van Thu Viec Dai", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), LocalDate.of(2026, 3, 31),
                ContractType.PROBATION, Region.VUNG_I, null,
                PayBasis.MONTHLY, null, new BigDecimal("10000000"),
                new BigDecimal("8500000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, null, null);

        assertThatThrownBy(() -> employeeService.createEmployee(req, null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PROBATION_TOO_LONG"));
    }

    @Test
    void minWageHourOf_UsesSeededRules() {        var rule = new SalaryRule();
        rule.setRuleType("CALC");
        rule.setRuleKey("MIN_WAGE_HOUR_VUNG_I");
        rule.setRuleValue(new BigDecimal("25500"));
        rule.setEffectiveFrom(LocalDate.of(2026, 1, 1));
        when(salaryRuleRepository.findAll()).thenReturn(List.of(rule));

        assertThat(employeeService.minWageHourOf(Region.VUNG_I, LocalDate.of(2026, 9, 30)))
                .isEqualByComparingTo(new BigDecimal("25500"));
    }

    @Test
    void maxProbationDays_ByLevel() {
        // Đ25: quản lý 180; CĐ trở lên 60; trung cấp 30; khác 6
        assertThat(EmployeeService.maxProbationDays(null, true)).isEqualTo(180);
        assertThat(EmployeeService.maxProbationDays(
                EducationLevel.UNIVERSITY, false)).isEqualTo(60);
        assertThat(EmployeeService.maxProbationDays(
                EducationLevel.COLLEGE, false)).isEqualTo(60);
        assertThat(EmployeeService.maxProbationDays(
                EducationLevel.VOCATIONAL, false)).isEqualTo(30);
        assertThat(EmployeeService.maxProbationDays(
                EducationLevel.OTHER, false)).isEqualTo(6);
    }

    @Test
    void update_ProbationTooLongRejected() {
        // Thử việc 60 ngày với trình độ OTHER (tối đa 6) → chặn (Đ25 BLLĐ)
        var emp = new Employee();
        emp.setId(1L);
        emp.setCode("NV-00001");
        emp.setFullName("Nguyen Van Thu Viec");
        emp.setContractType(ContractType.PROBATION);
        emp.setRegion(Region.VUNG_I);
        emp.setPayBasis(PayBasis.MONTHLY);
        emp.setBaseSalary(new BigDecimal("6000000"));
        emp.setStartDate(LocalDate.of(2026, 1, 1));
        emp.setDependents(0);
        when(employeeRepository.findById(1L)).thenReturn(java.util.Optional.of(emp));
        var req = new UpdateEmployeeRequest(
                null, null, null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 3, 1), null, null, null, null, null, null, null,
                null, null, null, null, null, null, null, null, null, null, null, null, null, null);

        assertThatThrownBy(() -> employeeService.updateEmployee(1L, req))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PROBATION_TOO_LONG"));
    }

    @Test
    void create_ContractBelowFloorRejected() {
        // Mức khoán 4tr dưới tối thiểu vùng I (5,31tr) → chặn
        var rule = new SalaryRule();
        rule.setRuleType("CALC");
        rule.setRuleKey("MIN_WAGE_VUNG_I");
        rule.setRuleValue(new BigDecimal("5310000"));
        rule.setEffectiveFrom(LocalDate.of(2026, 1, 1));
        when(salaryRuleRepository.findAll()).thenReturn(List.of(rule));
        var req = new CreateEmployeeRequest(
                "Nguyen Van Khoan", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), null, ContractType.FIXED_TERM, Region.VUNG_I, null,
                PayBasis.CONTRACT, new BigDecimal("4000000"), null,
                new BigDecimal("5310000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, null, null);

        assertThatThrownBy(() -> employeeService.createEmployee(req, null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAY_RATE_BELOW_MINIMUM"));
    }

    @Test
    void create_DailyBelowStrictFloorRejected() {
        // Đơn giá ngày 210k: qua được sàn cũ (5,31tr ÷ 26 ≈ 204k) nhưng dưới sàn
        // chặn kín (5,31tr ÷ 24 = 221.250đ) → chặn để không lọt sàn tháng ngắn
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        var req = new CreateEmployeeRequest(
                "Nguyen Van Ngay", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), null, ContractType.FIXED_TERM, Region.VUNG_I, null,
                PayBasis.DAILY, new BigDecimal("210000"), null,
                new BigDecimal("6000000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, null, null);

        assertThatThrownBy(() -> employeeService.createEmployee(req, null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAY_RATE_BELOW_MINIMUM"));
    }

    @Test
    void create_RevenueMissingCommissionRejected() {        // Lương doanh thu thiếu tỉ lệ hoa hồng → chặn
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        var req = new CreateEmployeeRequest(
                "Nguyen Van Doanh Thu", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), null, ContractType.FIXED_TERM, Region.VUNG_I, null,
                PayBasis.REVENUE, null, null,
                new BigDecimal("6000000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, null, null);

        assertThatThrownBy(() -> employeeService.createEmployee(req, null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("COMMISSION_REQUIRED"));
    }

    @Test
    void create_RevenueMissingTargetRejected() {
        // Có hoa hồng nhưng thiếu chỉ tiêu → mọi đồng doanh số thành "vượt",
        // chặn từ lúc tạo (khoán 100% thật thì đặt chỉ tiêu = 0)
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        var req = new CreateEmployeeRequest(
                "Nguyen Van Doanh Thu", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), null, ContractType.FIXED_TERM, Region.VUNG_I, null,
                PayBasis.REVENUE, null, null,
                new BigDecimal("6000000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, new BigDecimal("5"), null, null, null, null);

        assertThatThrownBy(() -> employeeService.createEmployee(req, null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("REVENUE_TARGET_REQUIRED"));
    }

    @Test
    void create_NegativeInsurableAllowanceRejected() {
        // Phụ cấp đóng BH âm → chặn
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        var req = new CreateEmployeeRequest(
                "Nguyen Van Phu Cap", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), null, ContractType.FIXED_TERM, Region.VUNG_I, null,
                PayBasis.MONTHLY, null, null,
                new BigDecimal("6000000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, new BigDecimal("-100000"), null, null);

        assertThatThrownBy(() -> employeeService.createEmployee(req, null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("INVALID_ALLOWANCE"));
    }

    private static CreateEmployeeRequest coefficientRequest(
            BigDecimal coefficient, BigDecimal payRate) {
        return new CreateEmployeeRequest(
                "Nguyen Van He So", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), null, ContractType.FIXED_TERM, Region.VUNG_I, null,
                PayBasis.COEFFICIENT, payRate, null,
                new BigDecimal("6000000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, coefficient, CoefficientBase.STATE_BASE);
    }

    @Test
    void create_CoefficientMissingRejected() {
        // Lương hệ số thiếu hệ số → chặn (chưa dùng tới quy tắc nên không stub)
        assertThatThrownBy(() -> employeeService.createEmployee(coefficientRequest(null, null), null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("COEFFICIENT_REQUIRED"));
    }

    @Test
    void create_CoefficientBelowMinRejected() {
        // Hệ số 1.0 × lương cơ sở 2,53tr = 2,53tr < tối thiểu vùng I 5,31tr → chặn
        when(salaryRuleRepository.findAll()).thenReturn(List.of());

        assertThatThrownBy(() -> employeeService.createEmployee(
                coefficientRequest(new BigDecimal("1.0"), null), null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("COEFFICIENT_BELOW_MINIMUM"));
    }

    @Test
    void create_DepartmentTrimmed() {
        // Tên phòng thừa khoảng trắng được chuẩn hóa để khớp phân bổ chi phí
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        when(codeGenerator.nextCode(anyString(), anyString(), any(), any()))
                .thenReturn("NV-00001");
        when(employeeRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));
        var req = new CreateEmployeeRequest(
                "Nguyen Van Phong", null, null, null, null, null, null, "  Kinh doanh  ", null,
                LocalDate.of(2026, 1, 1), null, ContractType.FIXED_TERM, Region.VUNG_I, null,
                PayBasis.MONTHLY, null, null,
                new BigDecimal("6000000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, null, null);

        var res = employeeService.createEmployee(req, null, 1L);

        assertThat(res.department()).isEqualTo("Kinh doanh");
    }

    @Test
    void create_CoefficientProbationBelow85Rejected() {
        // Thử việc hệ số 2.5 (quy đổi 6,325tr, qua sàn vùng) so với lương chính thức
        // 8tr = 79% < 85% → chặn (so bằng lương quy đổi chứ không phải lương đóng BH)
        when(salaryRuleRepository.findAll()).thenReturn(List.of());
        var req = new CreateEmployeeRequest(
                "Nguyen Van Thu Viec", null, null, null, null, null, null, null, null,
                LocalDate.of(2026, 1, 1), null, ContractType.PROBATION, Region.VUNG_I, null,
                PayBasis.COEFFICIENT, null, new BigDecimal("8000000"),
                new BigDecimal("6000000"), null, null, null, null, 0, null, false, List.of(),
                null, null, null, null, null, null, new BigDecimal("2.5"), CoefficientBase.STATE_BASE);

        assertThatThrownBy(() -> employeeService.createEmployee(req, null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PROBATION_WAGE_TOO_LOW"));
    }

    @Test
    void create_CoefficientWithPayRateRejected() {        // Lương hệ số không dùng đơn giá → chặn (chưa dùng tới quy tắc nên không stub)
        assertThatThrownBy(() -> employeeService.createEmployee(
                coefficientRequest(new BigDecimal("3.0"), new BigDecimal("1000")), null, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAY_RATE_NOT_ALLOWED"));
    }
}
