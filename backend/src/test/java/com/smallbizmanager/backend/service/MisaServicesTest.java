package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.request.CostAllocationRequest;
import com.smallbizmanager.backend.dto.request.KpiRecordRequest;
import com.smallbizmanager.backend.dto.request.PaymentVoucherRequest;
import com.smallbizmanager.backend.dto.request.PayrollCustomItemRequest;
import com.smallbizmanager.backend.dto.request.SalaryTemplateRequest;
import com.smallbizmanager.backend.dto.request.TemplateItemRequest;
import com.smallbizmanager.backend.entity.CostAllocation;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.entity.PayrollCustomItem;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.entity.SalaryTemplate;
import com.smallbizmanager.backend.entity.TemplateItem;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.enums.RunType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CostAllocationRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.KpiRecordRepository;
import com.smallbizmanager.backend.repository.PaymentVoucherRepository;
import com.smallbizmanager.backend.repository.PayrollCustomItemRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
import com.smallbizmanager.backend.repository.SalaryTemplateRepository;
import com.smallbizmanager.backend.repository.TemplateItemRepository;

// Nghiệp vụ MISA mới: KPI, phân bổ chi phí, phiếu chi + công nợ, mẫu bảng lương
@ExtendWith(MockitoExtension.class)
class MisaServicesTest {

    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    SalaryRuleRepository salaryRuleRepository;
    @Mock
    KpiRecordRepository kpiRecordRepository;
    @Mock
    CostAllocationRepository costAllocationRepository;
    @Mock
    PaymentVoucherRepository paymentVoucherRepository;
    @Mock
    PayrollRepository payrollRepository;
    @Mock
    SalaryTemplateRepository salaryTemplateRepository;
    @Mock
    TemplateItemRepository templateItemRepository;
    @Mock
    PayrollCustomItemRepository payrollCustomItemRepository;

    @Mock
    PayrollService payrollService;

    @InjectMocks
    KpiRecordService kpiRecordService;
    @InjectMocks
    CostAllocationService costAllocationService;
    @InjectMocks
    PaymentVoucherService paymentVoucherService;
    @InjectMocks
    SalaryTemplateService salaryTemplateService;
    @InjectMocks
    PayrollCustomItemService payrollCustomItemService;

    private static Employee employee() {
        Employee e = new Employee();
        e.setId(1L);
        e.setCode("NV-00001");
        e.setFullName("Nguyen Van A");
        e.setPayBasis(PayBasis.MONTHLY);
        e.setDepartment("Kinh doanh");
        e.setStartDate(LocalDate.of(2024, 1, 1));
        return e;
    }

    private static SalaryRule rule(String type, String key, String value) {
        SalaryRule r = new SalaryRule();
        r.setRuleType(type);
        r.setRuleKey(key);
        r.setRuleValue(new BigDecimal(value));
        r.setUnit("TEST");
        r.setEffectiveFrom(LocalDate.of(2024, 1, 1));
        return r;
    }

    @Test
    void kpi_AutoAmountFromScoreTimesUnit() {
        // Điểm 80 × đơn giá 50k = 4tr khi không nhập tiền
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee()));
        when(salaryRuleRepository.findAll())
                .thenReturn(List.of(rule("CALC", "KPI_UNIT", "50000")));
        when(kpiRecordRepository.findByEmployeeIdAndPeriod(1L, "2026-09"))
                .thenReturn(Optional.empty());
        when(kpiRecordRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var res = kpiRecordService.upsert(
                new KpiRecordRequest(1L, "2026-09", new BigDecimal("80"), null, null));

        assertThat(res.amount()).isEqualByComparingTo(new BigDecimal("4000000"));
    }

    @Test
    void kpi_OverlappingUnitsPickLatest() {
        // 2 dòng KPI_UNIT cùng hiệu lực: lấy dòng hiệu lực muộn nhất (50k),
        // không cộng dồn thành 80k
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee()));
        var oldUnit = rule("CALC", "KPI_UNIT", "30000");
        var newUnit = rule("CALC", "KPI_UNIT", "50000");
        newUnit.setEffectiveFrom(LocalDate.of(2026, 6, 1));
        when(salaryRuleRepository.findAll()).thenReturn(List.of(oldUnit, newUnit));
        when(kpiRecordRepository.findByEmployeeIdAndPeriod(1L, "2026-09"))
                .thenReturn(Optional.empty());
        when(kpiRecordRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var res = kpiRecordService.upsert(
                new KpiRecordRequest(1L, "2026-09", new BigDecimal("80"), null, null));

        assertThat(res.amount()).isEqualByComparingTo(new BigDecimal("4000000"));
    }

    @Test
    void kpi_InvalidScoreRejected() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee()));

        assertThatThrownBy(() -> kpiRecordService.upsert(
                new KpiRecordRequest(1L, "2026-09", new BigDecimal("150"), null, null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("INVALID_KPI_SCORE"));
    }

    @Test
    void allocation_Over100Rejected() {
        // Phòng đã phân bổ 60%, thêm 50% nữa vượt 100% → chặn
        CostAllocation existing = new CostAllocation();
        existing.setId(9L);
        existing.setDepartment("Kinh doanh");
        existing.setCostObject("622");
        existing.setPercent(new BigDecimal("60"));
        when(costAllocationRepository.findByDepartmentOrderByCostObjectAsc("Kinh doanh"))
                .thenReturn(List.of(existing));

        assertThatThrownBy(() -> costAllocationService.create(
                new CostAllocationRequest("Kinh doanh", "641", new BigDecimal("50"), null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("ALLOCATION_OVER_100"));
    }

    @Test
    void voucher_FuturePaidDateRejected() {
        // Phiếu chi ghi ngày tương lai làm sai công nợ → chặn
        Payroll payroll = new Payroll();
        payroll.setPeriod("2026-09");
        payroll.setRunType(RunType.OFFICIAL);
        payroll.setStatus(PayrollStatus.APPROVED);
        payroll.setAttendanceSalary(new BigDecimal("10000000"));
        payroll.setNetSalary(new BigDecimal("10000000"));
        when(payrollRepository.findByPeriodAndRunTypeOrderById("2026-09", RunType.OFFICIAL))
                .thenReturn(List.of(payroll));
        when(paymentVoucherRepository.sumPaidByPeriod("2026-09")).thenReturn(BigDecimal.ZERO);

        assertThatThrownBy(() -> paymentVoucherService.create(
                new PaymentVoucherRequest("2026-09", new BigDecimal("1000000"),
                        PaymentMethod.BANK_TRANSFER, LocalDate.now().plusDays(1), null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("INVALID_PAID_DATE"));
    }

    @Test
    void voucher_OverRemainingRejectedAndLiabilityTracked() {
        // Kỳ chốt thực nhận 10tr, đã chi 3tr → chi thêm 8tr vượt 7tr còn lại → chặn;
        // công nợ còn 7tr, trạng thái PARTIAL
        Payroll payroll = new Payroll();
        payroll.setPeriod("2026-09");
        payroll.setRunType(RunType.OFFICIAL);
        payroll.setStatus(PayrollStatus.APPROVED);
        payroll.setAttendanceSalary(new BigDecimal("10000000"));
        payroll.setNetSalary(new BigDecimal("10000000"));
        when(payrollRepository.findByPeriodAndRunTypeOrderById("2026-09", RunType.OFFICIAL))
                .thenReturn(List.of(payroll));
        when(paymentVoucherRepository.sumPaidByPeriod("2026-09"))
                .thenReturn(new BigDecimal("3000000"));

        assertThatThrownBy(() -> paymentVoucherService.create(
                new PaymentVoucherRequest("2026-09", new BigDecimal("8000000"),
                        PaymentMethod.BANK_TRANSFER, null, null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("VOUCHER_OVER_REMAINING"));

        var liability = paymentVoucherService.liability("2026-09");
        assertThat(liability.totalNet()).isEqualByComparingTo(new BigDecimal("10000000"));
        assertThat(liability.paid()).isEqualByComparingTo(new BigDecimal("3000000"));
        assertThat(liability.remaining()).isEqualByComparingTo(new BigDecimal("7000000"));
        assertThat(liability.status()).isEqualTo("PARTIAL");
    }

    @Test
    void template_ApplySkipsExistingCodes() {
        // Mẫu 2 khoản áp vào kỳ: khoản đã có thì bỏ qua, chỉ sinh khoản mới
        SalaryTemplate template = new SalaryTemplate();
        template.setId(5L);
        template.setName("Mau kinh doanh");
        template.setActive(true);
        when(salaryTemplateRepository.findById(5L)).thenReturn(Optional.of(template));
        var item1 = new TemplateItem();
        item1.setCode("XANG");
        item1.setName("Xăng xe");
        item1.setDefaultAmount(new BigDecimal("1000000"));
        var item2 = new TemplateItem();
        item2.setCode("DIEN_THOAI");
        item2.setName("Điện thoại");
        item2.setDefaultAmount(new BigDecimal("500000"));
        when(templateItemRepository.findByTemplateIdOrderByCodeAsc(5L))
                .thenReturn(List.of(item1, item2));
        when(employeeRepository.findAll()).thenReturn(List.of(employee()));
        when(payrollCustomItemRepository.findByEmployeeIdAndPeriodAndCode(1L, "2026-09", "XANG"))
                .thenReturn(Optional.of(new PayrollCustomItem()));
        when(payrollCustomItemRepository.findByEmployeeIdAndPeriodAndCode(
                1L, "2026-09", "DIEN_THOAI")).thenReturn(Optional.empty());
        when(payrollCustomItemRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var created = salaryTemplateService.applyTemplate(5L, "2026-09");

        assertThat(created).hasSize(1);
        assertThat(created.get(0).code()).isEqualTo("DIEN_THOAI");
    }

    @Test
    void template_ApplySkipsOutOfPeriodEmployees() {
        // NV vào sau kỳ (10/2026) không sinh khoản mồ côi cho kỳ 09/2026
        SalaryTemplate template = new SalaryTemplate();
        template.setId(5L);
        template.setName("Mau chung");
        template.setActive(true);
        when(salaryTemplateRepository.findById(5L)).thenReturn(Optional.of(template));
        var item = new TemplateItem();
        item.setCode("XANG");
        item.setName("Xăng xe");
        item.setDefaultAmount(new BigDecimal("1000000"));
        when(templateItemRepository.findByTemplateIdOrderByCodeAsc(5L))
                .thenReturn(List.of(item));
        Employee active = employee();
        Employee future = employee();
        future.setId(2L);
        future.setCode("NV-00002");
        future.setStartDate(LocalDate.of(2026, 10, 5));
        when(employeeRepository.findAll()).thenReturn(List.of(active, future));
        when(payrollCustomItemRepository.findByEmployeeIdAndPeriodAndCode(
                any(), any(), any())).thenReturn(Optional.empty());
        when(payrollCustomItemRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        var created = salaryTemplateService.applyTemplate(5L, "2026-09");

        assertThat(created).hasSize(1);
        assertThat(created.get(0).employeeId()).isEqualTo(1L);
    }

    @Test
    void allocation_UpdateDuplicateRejected() {
        // Sửa đối tượng thành mã đã có trong phòng → 409 thay vì lỗi khóa duy nhất 500
        CostAllocation self = new CostAllocation();
        self.setId(1L);
        self.setDepartment("Kinh doanh");
        self.setCostObject("641");
        self.setPercent(new BigDecimal("40"));
        CostAllocation other = new CostAllocation();
        other.setId(2L);
        other.setDepartment("Kinh doanh");
        other.setCostObject("622");
        other.setPercent(new BigDecimal("60"));
        when(costAllocationRepository.findById(1L)).thenReturn(Optional.of(self));
        when(costAllocationRepository.findByDepartmentOrderByCostObjectAsc("Kinh doanh"))
                .thenReturn(List.of(self, other));

        assertThatThrownBy(() -> costAllocationService.update(1L,
                new CostAllocationRequest("Kinh doanh", "622", new BigDecimal("40"), null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("ALLOCATION_DUPLICATE"));
    }

    @Test
    void template_DeleteItemInUseRejected() {
        // Khoản mẫu đang sinh dữ liệu kỳ lương → chặn xóa, hướng ngừng mẫu
        when(templateItemRepository.existsById(7L)).thenReturn(true);
        when(payrollCustomItemRepository.existsByTemplateItemId(7L)).thenReturn(true);

        assertThatThrownBy(() -> salaryTemplateService.deleteItem(7L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("TEMPLATE_ITEM_IN_USE"));
    }

    @Test
    void template_CreateAndDuplicateNameRejected() {
        when(salaryTemplateRepository.findByName("Mau A"))
                .thenReturn(Optional.of(new SalaryTemplate()));

        assertThatThrownBy(() -> salaryTemplateService.createTemplate(
                new SalaryTemplateRequest("Mau A", null, true, null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("TEMPLATE_DUPLICATE"));
    }

    @Test
    void custom_FreeItemRequiresCodeAndName() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee()));

        assertThatThrownBy(() -> payrollCustomItemService.create(
                new PayrollCustomItemRequest(1L, "2026-09", null, null, null,
                        new BigDecimal("100000"), null, null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("CUSTOM_ITEM_INFO_REQUIRED"));
    }

    @Test
    void custom_DuplicateCodeRejected() {
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(employee()));
        when(payrollCustomItemRepository.findByEmployeeIdAndPeriodAndCode(1L, "2026-09", "XANG"))
                .thenReturn(Optional.of(new PayrollCustomItem()));

        assertThatThrownBy(() -> payrollCustomItemService.create(
                new PayrollCustomItemRequest(1L, "2026-09", null, "xang", "Xăng xe",
                        new BigDecimal("100000"), null, null)))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("CUSTOM_ITEM_DUPLICATE"));
    }
}
