package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.response.SupplierResponse;
import com.smallbizmanager.backend.entity.Supplier;
import com.smallbizmanager.backend.enums.SupplierStatus;
import com.smallbizmanager.backend.repository.SupplierRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service 
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class SupplierService {

    SupplierRepository supplierRepository;

    @Transactional(readOnly = true)
    public Page<SupplierResponse> getSuppliers(String search, SupplierStatus status, Pageable pageable){

        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";

        Page<Supplier> page = supplierRepository.getListSuppliers(keyword, status, pageable);

        List<Long> ids = page.map(Supplier::getId).toList();
        Map<Long, BigDecimal> orderDebts = ids.isEmpty()
                ? Map.of()
                : supplierRepository.findOrderDebtsBySupplierIds(ids).stream()
                        .collect(Collectors.toMap(
                                row -> ((Number) row[0]).longValue(),
                                row -> (BigDecimal) row[1]));

        return page.map(supplier -> toResponse(supplier,
                supplier.getOpeningBalance().add(orderDebts.getOrDefault(supplier.getId(), BigDecimal.ZERO))));
    }

    private SupplierResponse toResponse(Supplier supplier, BigDecimal debt){
        return new SupplierResponse(
            supplier.getId(),
            supplier.getCode(),
            supplier.getName(),
            supplier.getTaxCode(),
            supplier.getPhone(),
            supplier.getEmail(),
            supplier.getAddress(),
            supplier.getContactPerson(),
            supplier.getPaymentTerm(),
            supplier.getOpeningBalance(),
            supplier.getStatus(),
            debt
        );
    }
}
