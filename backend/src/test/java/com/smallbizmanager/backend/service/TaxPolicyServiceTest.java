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

import com.smallbizmanager.backend.dto.request.CreateTaxPolicyRequest;
import com.smallbizmanager.backend.dto.request.TaxBracketRequest;
import com.smallbizmanager.backend.entity.TaxBracket;
import com.smallbizmanager.backend.entity.TaxPolicy;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.TaxPolicyRepository;

@ExtendWith(MockitoExtension.class)
class TaxPolicyServiceTest {

    @Mock
    TaxPolicyRepository taxPolicyRepository;

    TaxPolicyService taxPolicyService;

    @BeforeEach
    void setUp() {
        taxPolicyService = new TaxPolicyService(taxPolicyRepository);
    }

    @Test
    void snapshot_layPolicyDauTienVaSapXepBacTheoGioiHanDuoi() {
        LocalDate date = LocalDate.of(2026, 9, 30);
        TaxPolicy policy = policy(2L, "Biểu thuế 5 bậc", "2026-07-01", null);
        policy.addBracket(bracket(2, "10000000", "30000000", "0.10"));
        policy.addBracket(bracket(1, "0", "10000000", "0.05"));

        when(taxPolicyRepository.findEffectiveAt(date)).thenReturn(List.of(policy));

        TaxPolicySnapshot snapshot = taxPolicyService.snapshot(date).orElseThrow();

        assertEquals(2L, snapshot.id());
        assertEquals(2, snapshot.brackets().size());
        assertEquals(0, new BigDecimal("0").compareTo(
                snapshot.brackets().get(0).lowerBound()));
        assertEquals(0, new BigDecimal("0.10").compareTo(
                snapshot.brackets().get(1).rate()));
    }

    @Test
    void snapshot_khongCoPolicy_rong() {
        LocalDate date = LocalDate.of(2019, 1, 1);
        when(taxPolicyRepository.findEffectiveAt(date)).thenReturn(List.of());

        assertTrue(taxPolicyService.snapshot(date).isEmpty());
        assertNull(taxPolicyService.findEffective(date));
    }

    @Test
    void create_bacBiHoac_khongLienTuc_baoLoi() {
        AppException gap = assertThrows(AppException.class, () -> taxPolicyService.create(
                request(List.of(
                        new TaxBracketRequest(new BigDecimal("0"),
                                new BigDecimal("10000000"), new BigDecimal("0.05")),
                        new TaxBracketRequest(new BigDecimal("12000000"),
                                null, new BigDecimal("0.10"))))));
        assertEquals("TAX_POLICY_BRACKETS_INVALID", gap.getCode());

        AppException noOpenEnd = assertThrows(AppException.class, () -> taxPolicyService.create(
                request(List.of(
                        new TaxBracketRequest(new BigDecimal("0"),
                                new BigDecimal("10000000"), new BigDecimal("0.05"))))));
        assertEquals("TAX_POLICY_BRACKETS_INVALID", noOpenEnd.getCode());
    }

    @Test
    void create_khoangHieuLucChongLan_baoLoi() {
        TaxPolicy existing = policy(1L, "Biểu thuế cũ", "2020-07-01", null);
        existing.addBracket(bracket(1, "0", null, "0.05"));
        when(taxPolicyRepository.findAllByOrderByEffectiveFromDesc())
                .thenReturn(List.of(existing));

        AppException e = assertThrows(AppException.class, () -> taxPolicyService.create(
                new CreateTaxPolicyRequest("Biểu thuế mới",
                        LocalDate.of(2026, 7, 1), null, null,
                        List.of(new TaxBracketRequest(BigDecimal.ZERO,
                                null, new BigDecimal("0.05"))))));
        assertEquals("TAX_POLICY_OVERLAP", e.getCode());
        verify(taxPolicyRepository, never()).save(any(TaxPolicy.class));
    }

    @Test
    void create_hopLe_sapXepBacVaChuanHoaSoLe() {
        when(taxPolicyRepository.findAllByOrderByEffectiveFromDesc()).thenReturn(List.of());
        when(taxPolicyRepository.save(any(TaxPolicy.class)))
                .thenAnswer(invocation -> invocation.getArgument(0));

        var response = taxPolicyService.create(new CreateTaxPolicyRequest(
                "  Biểu thuế mới  ", LocalDate.of(2026, 7, 1), null, "  Luật 109  ",
                List.of(
                        new TaxBracketRequest(new BigDecimal("10000000"),
                                null, new BigDecimal("0.1")),
                        new TaxBracketRequest(BigDecimal.ZERO,
                                new BigDecimal("10000000"), new BigDecimal("0.05")))));

        assertEquals("Biểu thuế mới", response.name());
        assertEquals("Luật 109", response.description());
        assertEquals(2, response.brackets().size());
        assertEquals(1, response.brackets().get(0).bracketOrder());
        assertEquals(2, response.brackets().get(1).bracketOrder());
        assertEquals(0, new BigDecimal("10000000.00").compareTo(
                response.brackets().get(1).lowerBound()));
        assertEquals(0, new BigDecimal("0.1000").compareTo(
                response.brackets().get(1).rate()));
    }

    @Test
    void delete_policyDaHieuLuc_chiDongHieuLuc() {
        TaxPolicy existing = policy(1L, "Biểu thuế cũ", "2020-07-01", null);
        when(taxPolicyRepository.findById(1L)).thenReturn(Optional.of(existing));

        boolean hardDeleted = taxPolicyService.delete(1L);

        assertFalse(hardDeleted);
        assertEquals(LocalDate.now().minusDays(1), existing.getEffectiveTo());
        verify(taxPolicyRepository).save(existing);
        verify(taxPolicyRepository, never()).delete(any());
    }

    @Test
    void delete_policyChuaHieuLuc_xoaHan() {
        LocalDate future = LocalDate.now().plusDays(10);
        TaxPolicy existing = policy(1L, "Biểu thuế tương lai", future.toString(), null);
        when(taxPolicyRepository.findById(1L)).thenReturn(Optional.of(existing));

        boolean hardDeleted = taxPolicyService.delete(1L);

        assertTrue(hardDeleted);
        assertNull(existing.getEffectiveTo());
        verify(taxPolicyRepository).delete(existing);
    }

    private CreateTaxPolicyRequest request(List<TaxBracketRequest> brackets) {
        return new CreateTaxPolicyRequest("Biểu thuế test",
                LocalDate.of(2026, 7, 1), null, null, brackets);
    }

    private TaxPolicy policy(Long id, String name, String from, String to) {
        TaxPolicy policy = new TaxPolicy();
        policy.setId(id);
        policy.setName(name);
        policy.setEffectiveFrom(LocalDate.parse(from));
        policy.setEffectiveTo(to == null ? null : LocalDate.parse(to));
        return policy;
    }

    private TaxBracket bracket(int order, String lower, String upper, String rate) {
        TaxBracket bracket = new TaxBracket();
        bracket.setBracketOrder(order);
        bracket.setLowerBound(new BigDecimal(lower));
        bracket.setUpperBound(upper == null ? null : new BigDecimal(upper));
        bracket.setRate(new BigDecimal(rate));
        return bracket;
    }
}
