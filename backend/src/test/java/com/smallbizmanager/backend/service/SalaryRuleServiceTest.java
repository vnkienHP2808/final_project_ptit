package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.request.CreateSalaryRuleRequest;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.SalaryRuleKey;
import com.smallbizmanager.backend.enums.SalaryRuleType;
import com.smallbizmanager.backend.enums.SalaryRuleUnit;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;

@ExtendWith(MockitoExtension.class)
class SalaryRuleServiceTest {

    @Mock
    SalaryRuleRepository salaryRuleRepository;

    SalaryRuleService salaryRuleService;

    @BeforeEach
    void setUp() {
        salaryRuleService = new SalaryRuleService(salaryRuleRepository);
    }

    private SalaryRule rule(SalaryRuleKey key, String value, String from, String to) {
        SalaryRule rule = new SalaryRule();
        rule.setRuleType(key.getType());
        rule.setRuleKey(key);
        rule.setRuleValue(new BigDecimal(value));
        rule.setUnit(key.getUnit());
        rule.setEffectiveFrom(LocalDate.parse(from));
        rule.setEffectiveTo(to == null ? null : LocalDate.parse(to));
        return rule;
    }

    @Test
    void snapshot_layBanMoiNhat_khiCoNhieuBanGhi() {
        LocalDate date = LocalDate.of(2026, 9, 30);
        when(salaryRuleRepository.findEffectiveAt(date)).thenReturn(List.of(
                rule(SalaryRuleKey.OVERTIME_NORMAL_RATE, "2", "2026-06-01", null),
                rule(SalaryRuleKey.OVERTIME_NORMAL_RATE, "1.5", "2026-01-01", null)));

        SalaryRuleSnapshot snapshot = salaryRuleService.snapshot(date);

        assertEquals(0, new BigDecimal("2").compareTo(
                snapshot.value(SalaryRuleKey.OVERTIME_NORMAL_RATE, BigDecimal.ZERO)));
        // key không có trong DB thì dùng mặc định truyền vào
        assertEquals(0, new BigDecimal("3").compareTo(
                snapshot.value(SalaryRuleKey.OVERTIME_HOLIDAY_RATE, new BigDecimal("3"))));
    }

    @Test
    void create_tuSuyTypeVaUnit_chuanHoa4SoLe() {
        when(salaryRuleRepository.findByRuleTypeAndRuleKeyOrderByEffectiveFromAsc(
                SalaryRuleType.OVERTIME, SalaryRuleKey.OVERTIME_NORMAL_RATE))
                .thenReturn(List.of());
        when(salaryRuleRepository.save(any(SalaryRule.class)))
                .thenAnswer(invocation -> invocation.getArgument(0));

        var response = salaryRuleService.create(new CreateSalaryRuleRequest(
                SalaryRuleKey.OVERTIME_NORMAL_RATE, new BigDecimal("1.5"),
                LocalDate.of(2026, 1, 1), null, "Hệ số làm thêm"));

        assertEquals(SalaryRuleType.OVERTIME, response.ruleType());
        assertEquals(SalaryRuleUnit.MULTIPLIER, response.unit());
        assertEquals(0, new BigDecimal("1.5000").compareTo(response.ruleValue()));
    }

    @Test
    void create_khoangHieuLucChongLan_baoLoi() {
        when(salaryRuleRepository.findByRuleTypeAndRuleKeyOrderByEffectiveFromAsc(
                SalaryRuleType.OVERTIME, SalaryRuleKey.OVERTIME_NORMAL_RATE))
                .thenReturn(List.of(rule(SalaryRuleKey.OVERTIME_NORMAL_RATE, "1.5",
                        "2026-01-01", null)));

        AppException e = assertThrows(AppException.class, () -> salaryRuleService.create(
                new CreateSalaryRuleRequest(SalaryRuleKey.OVERTIME_NORMAL_RATE,
                        new BigDecimal("2"), LocalDate.of(2026, 6, 1), null, null)));
        assertEquals("SALARY_RULE_OVERLAP", e.getCode());
    }

    @Test
    void create_tyLeVuot1_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> salaryRuleService.create(
                new CreateSalaryRuleRequest(SalaryRuleKey.INSURANCE_BHXH_BHYT_RATE,
                        new BigDecimal("1.5"), LocalDate.of(2026, 1, 1), null, null)));
        assertEquals("SALARY_RULE_VALUE_INVALID", e.getCode());
    }

    @Test
    void delete_quyTacDaHieuLuc_chiDongHieuLuc() {
        SalaryRule existing = rule(SalaryRuleKey.OVERTIME_NORMAL_RATE, "1.5",
                "2026-01-01", null);
        existing.setId(1L);
        when(salaryRuleRepository.findById(1L)).thenReturn(Optional.of(existing));

        boolean hardDeleted = salaryRuleService.delete(1L);

        assertFalse(hardDeleted);
        assertEquals(LocalDate.now().minusDays(1), existing.getEffectiveTo());
        verify(salaryRuleRepository).save(existing);
        verify(salaryRuleRepository, never()).delete(any());
    }

    @Test
    void delete_quyTacChuaHieuLuc_xoaHan() {
        LocalDate future = LocalDate.now().plusDays(10);
        SalaryRule existing = rule(SalaryRuleKey.OVERTIME_NORMAL_RATE, "1.5",
                future.toString(), null);
        existing.setId(1L);
        when(salaryRuleRepository.findById(1L)).thenReturn(Optional.of(existing));

        boolean hardDeleted = salaryRuleService.delete(1L);

        assertTrue(hardDeleted);
        assertNull(existing.getEffectiveTo());
        verify(salaryRuleRepository).delete(existing);
    }
}
