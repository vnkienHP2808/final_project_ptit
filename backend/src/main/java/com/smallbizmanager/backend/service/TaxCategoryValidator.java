package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.LocalDate;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;


@Component
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class TaxCategoryValidator {

    TaxCategoryRepository taxCategoryRepository;

    public TaxCategory requireExists(Long id) {
        return taxCategoryRepository.findById(id) .orElseThrow(() -> new AppException("TAX_NOT_FOUND", "Không tìm thấy mức thuế", HttpStatus.NOT_FOUND));
    }


    public TaxCategory requireEffectiveOn(Long id, LocalDate date) {
        TaxCategory tax = requireExists(id);
        requireEffective(tax, date);
        return tax;
    }

    public void requireEffective(TaxCategory tax, LocalDate date) {
        if (tax.getEffectiveFrom().isAfter(date)) {
            throw new AppException("TAX_EXPIRED",
                    "Mức thuế '" + tax.getName() + "' chưa có hiệu lực tại ngày " + date,
                    HttpStatus.BAD_REQUEST);
        }
        if (tax.getEffectiveTo() != null && tax.getEffectiveTo().isBefore(date)) {
            throw new AppException("TAX_EXPIRED",
                    "Mức thuế '" + tax.getName() + "' đã hết hiệu lực tại ngày " + date,
                    HttpStatus.BAD_REQUEST);
        }
    }

    public TaxCategory findDefaultZeroRate(LocalDate date) {
        return taxCategoryRepository.findAll().stream()
                .filter(tc -> BigDecimal.ZERO.compareTo(tc.getRate()) == 0)
                .filter(tc -> effectiveOn(tc, date))
                .findFirst()
                .orElseThrow(() -> new AppException("TAX_CATEGORY_NOT_FOUND",
                        "Không tìm thấy mức thuế 0% mặc định còn hiệu lực",
                        HttpStatus.INTERNAL_SERVER_ERROR));
    }

    public boolean effectiveOn(TaxCategory tax, LocalDate date) {
        if (tax.getEffectiveFrom() == null || tax.getEffectiveFrom().isAfter(date)) {
            return false;
        }
        return tax.getEffectiveTo() == null || !tax.getEffectiveTo().isBefore(date);
    }
}
