package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.dto.request.CreateSalaryRuleRequest;
import com.smallbizmanager.backend.dto.request.UpdateSalaryRuleRequest;
import com.smallbizmanager.backend.dto.response.SalaryRuleResponse;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.Region;
import com.smallbizmanager.backend.enums.SalaryRuleKey;
import com.smallbizmanager.backend.enums.SalaryRuleType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// UC19: quản lý quy tắc lương theo thời gian + cung cấp snapshot cho PayrollService.
// Quy tắc trong DB được ưu tiên hơn mặc định application.yaml -> payroll.*;
// không có dòng hiệu lực thì tính lương dùng mặc định cũ, không thay đổi hành vi.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class SalaryRuleService {

    static final BigDecimal MAX_MONEY = new BigDecimal("99999999999.9999");

    SalaryRuleRepository salaryRuleRepository;

    // Nạp toàn bộ quy tắc đang hiệu lực tại ngày tính lương trong 1 query.
    @Transactional(readOnly = true)
    public SalaryRuleSnapshot snapshot(LocalDate date) {
        Map<SalaryRuleKey, BigDecimal> values = new EnumMap<>(SalaryRuleKey.class);
        // query đã sắp xếp effectiveFrom giảm dần: bản mới nhất thắng nếu dữ liệu cũ bị chồng lấn
        for (SalaryRule rule : salaryRuleRepository.findEffectiveAt(date)) {
            values.putIfAbsent(rule.getRuleKey(), rule.getRuleValue());
        }
        return new SalaryRuleSnapshot(values);
    }

    @Transactional(readOnly = true)
    public BigDecimal minimumWage(Region region, LocalDate date, BigDecimal fallback) {
        return snapshot(date).minimumWage(region, fallback);
    }

    @Transactional(readOnly = true)
    public List<SalaryRuleResponse> list(SalaryRuleType type, SalaryRuleKey key) {
        return salaryRuleRepository.findAllByOrderByRuleTypeAscRuleKeyAscEffectiveFromDesc()
                .stream()
                .filter(rule -> type == null || rule.getRuleType() == type)
                .filter(rule -> key == null || rule.getRuleKey() == key)
                .map(this::toResponse)
                .toList();
    }

    // Chỉ trả các quy tắc đang có hiệu lực, mỗi key 1 dòng mới nhất.
    @Transactional(readOnly = true)
    public List<SalaryRuleResponse> listEffective(LocalDate date) {
        Map<SalaryRuleKey, SalaryRule> effective = new EnumMap<>(SalaryRuleKey.class);
        for (SalaryRule rule : salaryRuleRepository.findEffectiveAt(date)) {
            effective.putIfAbsent(rule.getRuleKey(), rule);
        }
        return effective.values().stream().map(this::toResponse).toList();
    }

    @Transactional(readOnly = true)
    public SalaryRuleResponse get(Long id) {
        return toResponse(find(id));
    }

    @Transactional
    public SalaryRuleResponse create(CreateSalaryRuleRequest request) {
        SalaryRuleKey key = request.ruleKey();
        BigDecimal value = normalizeValue(key, request.ruleValue());
        validateDates(request.effectiveFrom(), request.effectiveTo());
        requireNoOverlap(key, request.effectiveFrom(), request.effectiveTo(), null);

        SalaryRule rule = new SalaryRule();
        rule.setRuleType(key.getType());
        rule.setRuleKey(key);
        rule.setRuleValue(value);
        rule.setUnit(key.getUnit());
        rule.setEffectiveFrom(request.effectiveFrom());
        rule.setEffectiveTo(request.effectiveTo());
        rule.setDescription(trimToNull(request.description()));
        return toResponse(salaryRuleRepository.save(rule));
    }

    @Transactional
    public SalaryRuleResponse update(Long id, UpdateSalaryRuleRequest request) {
        SalaryRule rule = find(id);
        BigDecimal value = normalizeValue(rule.getRuleKey(), request.ruleValue());
        validateDates(request.effectiveFrom(), request.effectiveTo());
        requireNoOverlap(rule.getRuleKey(), request.effectiveFrom(), request.effectiveTo(), id);

        rule.setRuleValue(value);
        rule.setEffectiveFrom(request.effectiveFrom());
        rule.setEffectiveTo(request.effectiveTo());
        rule.setDescription(trimToNull(request.description()));
        return toResponse(salaryRuleRepository.save(rule));
    }

    // Quy tắc chưa hiệu lực hoặc đã hết hiệu lực thì xoá hẳn; đang hiệu lực thì chỉ
    // đóng đến hết hôm qua để không làm sai lịch sử tính lương.
    @Transactional
    public boolean delete(Long id) {
        SalaryRule rule = find(id);
        LocalDate today = LocalDate.now(BusinessClockConfig.ZONE);
        boolean notStarted = !rule.getEffectiveFrom().isBefore(today);
        boolean alreadyExpired = rule.getEffectiveTo() != null
                && rule.getEffectiveTo().isBefore(today);
        if (notStarted || alreadyExpired) {
            salaryRuleRepository.delete(rule);
            return true;
        }
        rule.setEffectiveTo(today.minusDays(1));
        salaryRuleRepository.save(rule);
        return false;
    }

    private SalaryRule find(Long id) {
        return salaryRuleRepository.findById(id)
                .orElseThrow(() -> new AppException("SALARY_RULE_NOT_FOUND",
                        "Không tìm thấy quy tắc lương", HttpStatus.NOT_FOUND));
    }

    private BigDecimal normalizeValue(SalaryRuleKey key, BigDecimal value) {
        if (value == null) {
            throw new AppException("SALARY_RULE_VALUE_REQUIRED",
                    "Giá trị quy tắc không được để trống", HttpStatus.BAD_REQUEST);
        }
        if (value.signum() < 0) {
            throw new AppException("SALARY_RULE_VALUE_INVALID",
                    "Giá trị quy tắc không được âm", HttpStatus.BAD_REQUEST);
        }
        switch (key.getUnit()) {
            case RATE -> {
                if (value.compareTo(BigDecimal.ONE) > 0) {
                    throw invalidValue(key, "phải nằm trong khoảng 0–1 (0.095 = 9,5%)");
                }
            }
            case MULTIPLIER -> {
                if (value.signum() == 0 || value.compareTo(new BigDecimal("100")) > 0) {
                    throw invalidValue(key, "phải lớn hơn 0 và không quá 100");
                }
            }
            case DAYS -> {
                if (value.stripTrailingZeros().scale() > 0
                        || value.compareTo(new BigDecimal("31")) > 0) {
                    throw invalidValue(key, "phải là số nguyên từ 0 đến 31");
                }
            }
            case HOURS -> {
                if (value.signum() == 0 || value.compareTo(new BigDecimal("24")) > 0) {
                    throw invalidValue(key, "phải lớn hơn 0 và không quá 24");
                }
            }
            case VND -> {
                if (value.compareTo(MAX_MONEY) > 0) {
                    throw invalidValue(key, "vượt quá giới hạn lưu trữ");
                }
            }
        }
        return value.setScale(4, RoundingMode.HALF_UP);
    }

    private AppException invalidValue(SalaryRuleKey key, String detail) {
        return new AppException("SALARY_RULE_VALUE_INVALID",
                "Giá trị %s %s".formatted(key.getLabel(), detail), HttpStatus.BAD_REQUEST);
    }

    private void validateDates(LocalDate from, LocalDate to) {
        if (to != null && to.isBefore(from)) {
            throw new AppException("SALARY_RULE_DATE_INVALID",
                    "Ngày kết thúc hiệu lực phải sau hoặc bằng ngày bắt đầu",
                    HttpStatus.BAD_REQUEST);
        }
    }

    // Một key chỉ được có tối đa 1 dòng hiệu lực tại mỗi thời điểm.
    private void requireNoOverlap(SalaryRuleKey key, LocalDate from, LocalDate to, Long excludeId) {
        for (SalaryRule existing : salaryRuleRepository
                .findByRuleTypeAndRuleKeyOrderByEffectiveFromAsc(key.getType(), key)) {
            if (excludeId != null && excludeId.equals(existing.getId())) {
                continue;
            }
            boolean startsBeforeExistingEnds = to == null || !existing.getEffectiveFrom().isAfter(to);
            boolean endsAfterExistingStarts = existing.getEffectiveTo() == null
                    || !existing.getEffectiveTo().isBefore(from);
            if (startsBeforeExistingEnds && endsAfterExistingStarts) {
                throw new AppException("SALARY_RULE_OVERLAP",
                        "Quy tắc %s đã có khoảng hiệu lực chồng lấn (%s – %s)"
                                .formatted(key.getLabel(), existing.getEffectiveFrom(),
                                        existing.getEffectiveTo() == null
                                                ? "nay"
                                                : existing.getEffectiveTo()),
                        HttpStatus.CONFLICT);
            }
        }
    }

    private String trimToNull(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    private SalaryRuleResponse toResponse(SalaryRule rule) {
        return new SalaryRuleResponse(
                rule.getId(),
                rule.getRuleType(),
                rule.getRuleKey(),
                rule.getRuleKey().getLabel(),
                rule.getRuleValue(),
                rule.getUnit(),
                rule.getEffectiveFrom(),
                rule.getEffectiveTo(),
                rule.getDescription());
    }
}
