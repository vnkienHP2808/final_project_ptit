package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.dto.request.CreateTaxPolicyRequest;
import com.smallbizmanager.backend.dto.request.TaxBracketRequest;
import com.smallbizmanager.backend.dto.request.UpdateTaxPolicyRequest;
import com.smallbizmanager.backend.dto.response.TaxBracketResponse;
import com.smallbizmanager.backend.dto.response.TaxPolicyResponse;
import com.smallbizmanager.backend.entity.TaxBracket;
import com.smallbizmanager.backend.entity.TaxPolicy;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.TaxPolicyRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Quản lý biểu thuế TNCN lũy tiến theo thời gian.
// - Mỗi policy là một bộ bậc thuế hoàn chỉnh (không trộn bậc của policy khác).
// - PayrollService chỉ lấy policy đang hiệu lực tại ngày cuối kỳ lương.
// - Các tham số định lượng khác (giảm trừ, thử việc...) vẫn nằm trong salary_rules.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class TaxPolicyService {

    static final BigDecimal ZERO = BigDecimal.ZERO;
    static final BigDecimal ONE = BigDecimal.ONE;

    TaxPolicyRepository taxPolicyRepository;

    @Transactional(readOnly = true)
    public Optional<TaxPolicySnapshot> snapshot(LocalDate date) {
        return taxPolicyRepository.findEffectiveAt(date).stream()
                .findFirst()
                .map(this::toSnapshot);
    }

    @Transactional(readOnly = true)
    public TaxPolicyResponse findEffective(LocalDate date) {
        return taxPolicyRepository.findEffectiveAt(date).stream()
                .findFirst()
                .map(this::toResponse)
                .orElse(null);
    }

    @Transactional(readOnly = true)
    public List<TaxPolicyResponse> list() {
        return taxPolicyRepository.findAllWithBrackets().stream()
                .map(this::toResponse)
                .toList();
    }

    @Transactional(readOnly = true)
    public TaxPolicyResponse get(Long id) {
        return toResponse(find(id));
    }

    @Transactional
    public TaxPolicyResponse create(CreateTaxPolicyRequest request) {
        validateDates(request.effectiveFrom(), request.effectiveTo());
        List<TaxBracketRequest> brackets = validateBrackets(request.brackets());
        requireNoOverlap(request.effectiveFrom(), request.effectiveTo(), null);

        TaxPolicy policy = new TaxPolicy();
        apply(policy, request.name(), request.effectiveFrom(), request.effectiveTo(),
                request.description(), brackets);
        return toResponse(taxPolicyRepository.save(policy));
    }

    @Transactional
    public TaxPolicyResponse update(Long id, UpdateTaxPolicyRequest request) {
        TaxPolicy policy = find(id);
        validateDates(request.effectiveFrom(), request.effectiveTo());
        List<TaxBracketRequest> brackets = validateBrackets(request.brackets());
        requireNoOverlap(request.effectiveFrom(), request.effectiveTo(), id);

        // Flush the orphan removal before inserting the replacements. The new
        // brackets reuse bracket_order starting at 1, so an insert scheduled
        // before the delete would violate uq_tax_brackets_policy_order.
        policy.getBrackets().clear();
        taxPolicyRepository.saveAndFlush(policy);

        apply(policy, request.name(), request.effectiveFrom(), request.effectiveTo(),
                request.description(), brackets);
        return toResponse(taxPolicyRepository.save(policy));
    }

    // Policy chưa bắt đầu hoặc đã hết hiệu lực thì xóa hẳn; đang hiệu lực thì đóng đến hết hôm qua.
    @Transactional
    public boolean delete(Long id) {
        TaxPolicy policy = find(id);
        LocalDate today = LocalDate.now(BusinessClockConfig.ZONE);
        boolean notStarted = !policy.getEffectiveFrom().isBefore(today);
        boolean alreadyExpired = policy.getEffectiveTo() != null
                && policy.getEffectiveTo().isBefore(today);
        if (notStarted || alreadyExpired) {
            taxPolicyRepository.delete(policy);
            return true;
        }
        policy.setEffectiveTo(today.minusDays(1));
        taxPolicyRepository.save(policy);
        return false;
    }

    private TaxPolicy find(Long id) {
        return taxPolicyRepository.findById(id)
                .orElseThrow(() -> new AppException("TAX_POLICY_NOT_FOUND",
                        "Không tìm thấy biểu thuế TNCN", HttpStatus.NOT_FOUND));
    }

    private void apply(TaxPolicy policy, String name, LocalDate from, LocalDate to,
            String description, List<TaxBracketRequest> brackets) {
        policy.setName(name.trim());
        policy.setEffectiveFrom(from);
        policy.setEffectiveTo(to);
        policy.setDescription(trimToNull(description));

        List<TaxBracket> entities = new ArrayList<>();
        int order = 1;
        for (TaxBracketRequest bracket : brackets) {
            TaxBracket entity = new TaxBracket();
            entity.setBracketOrder(order++);
            entity.setLowerBound(bracket.lowerBound().setScale(2, RoundingMode.HALF_UP));
            entity.setUpperBound(bracket.upperBound() == null
                    ? null
                    : bracket.upperBound().setScale(2, RoundingMode.HALF_UP));
            entity.setRate(bracket.rate().setScale(4, RoundingMode.HALF_UP));
            entities.add(entity);
        }
        policy.replaceBrackets(entities);
    }

    // Bậc thuế phải liên tục: bắt đầu 0, bậc sau nối tiếp bậc trước, bậc cuối upperBound = null.
    private List<TaxBracketRequest> validateBrackets(List<TaxBracketRequest> brackets) {
        if (brackets == null || brackets.isEmpty()) {
            throw invalidBrackets("Biểu thuế phải có ít nhất một bậc");
        }
        if (brackets.stream().anyMatch(b -> b == null
                || b.lowerBound() == null
                || b.rate() == null)) {
            throw invalidBrackets("Giới hạn dưới và thuế suất không được để trống");
        }
        if (brackets.size() > 20) {
            throw invalidBrackets("Biểu thuế tối đa 20 bậc");
        }

        List<TaxBracketRequest> sorted = brackets.stream()
                .sorted(Comparator.comparing(TaxBracketRequest::lowerBound))
                .toList();
        BigDecimal expectedLower = ZERO;
        for (int i = 0; i < sorted.size(); i++) {
            TaxBracketRequest bracket = sorted.get(i);
            if (bracket.lowerBound().compareTo(ZERO) < 0
                    || (bracket.upperBound() != null && bracket.upperBound().compareTo(ZERO) < 0)) {
                throw invalidBrackets("Giới hạn bậc thuế không được âm");
            }
            if (bracket.lowerBound().compareTo(expectedLower) != 0) {
                throw invalidBrackets("Bậc %d phải bắt đầu từ %s"
                        .formatted(i + 1, expectedLower.toPlainString()));
            }
            if (bracket.rate().compareTo(ZERO) < 0 || bracket.rate().compareTo(ONE) > 0) {
                throw invalidBrackets("Thuế suất phải nằm trong khoảng 0–1");
            }
            if (bracket.upperBound() == null) {
                if (i != sorted.size() - 1) {
                    throw invalidBrackets("Chỉ bậc cuối cùng được để trống giới hạn trên");
                }
            } else {
                if (bracket.upperBound().compareTo(bracket.lowerBound()) <= 0) {
                    throw invalidBrackets("Giới hạn trên của bậc %d phải lớn hơn giới hạn dưới"
                            .formatted(i + 1));
                }
                if (i == sorted.size() - 1) {
                    throw invalidBrackets("Bậc cuối cùng phải để trống giới hạn trên");
                }
                expectedLower = bracket.upperBound();
            }
        }
        return sorted;
    }

    private void requireNoOverlap(LocalDate from, LocalDate to, Long excludeId) {
        for (TaxPolicy existing : taxPolicyRepository.findAllByOrderByEffectiveFromDesc()) {
            if (excludeId != null && excludeId.equals(existing.getId())) {
                continue;
            }
            boolean startsBeforeExistingEnds = to == null || !existing.getEffectiveFrom().isAfter(to);
            boolean endsAfterExistingStarts = existing.getEffectiveTo() == null
                    || !existing.getEffectiveTo().isBefore(from);
            if (startsBeforeExistingEnds && endsAfterExistingStarts) {
                throw new AppException("TAX_POLICY_OVERLAP",
                        "Biểu thuế đã có khoảng hiệu lực chồng lấn (%s – %s)"
                                .formatted(existing.getEffectiveFrom(),
                                        existing.getEffectiveTo() == null
                                                ? "nay"
                                                : existing.getEffectiveTo()),
                        HttpStatus.CONFLICT);
            }
        }
    }

    private void validateDates(LocalDate from, LocalDate to) {
        if (from == null) {
            throw new AppException("TAX_POLICY_DATE_INVALID",
                    "Ngày bắt đầu hiệu lực không được để trống", HttpStatus.BAD_REQUEST);
        }
        if (to != null && to.isBefore(from)) {
            throw new AppException("TAX_POLICY_DATE_INVALID",
                    "Ngày kết thúc hiệu lực phải sau hoặc bằng ngày bắt đầu",
                    HttpStatus.BAD_REQUEST);
        }
    }

    private AppException invalidBrackets(String message) {
        return new AppException("TAX_POLICY_BRACKETS_INVALID", message, HttpStatus.BAD_REQUEST);
    }

    private String trimToNull(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    private TaxPolicySnapshot toSnapshot(TaxPolicy policy) {
        List<TaxPolicySnapshot.Bracket> brackets = policy.getBrackets().stream()
                .map(bracket -> new TaxPolicySnapshot.Bracket(
                        bracket.getBracketOrder(),
                        bracket.getLowerBound(),
                        bracket.getUpperBound(),
                        bracket.getRate()))
                .toList();
        return new TaxPolicySnapshot(policy.getId(), policy.getName(),
                policy.getEffectiveFrom(), policy.getEffectiveTo(), brackets);
    }

    private TaxPolicyResponse toResponse(TaxPolicy policy) {
        List<TaxBracketResponse> brackets = policy.getBrackets().stream()
                .map(bracket -> new TaxBracketResponse(
                        bracket.getId(),
                        bracket.getBracketOrder(),
                        bracket.getLowerBound(),
                        bracket.getUpperBound(),
                        bracket.getRate()))
                .toList();
        return new TaxPolicyResponse(policy.getId(), policy.getName(),
                policy.getEffectiveFrom(), policy.getEffectiveTo(),
                policy.getDescription(), brackets);
    }
}
