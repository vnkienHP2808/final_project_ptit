package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.CreateSupplierRequest;
import com.smallbizmanager.backend.dto.request.UpdateSupplierRequest;
import com.smallbizmanager.backend.dto.response.PurchaseOrderSummaryResponse;
import com.smallbizmanager.backend.dto.response.SupplierPaymentResponse;
import com.smallbizmanager.backend.dto.response.SupplierResponse;
import com.smallbizmanager.backend.entity.Supplier;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.enums.SupplierStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.PurchaseOrderRepository;
import com.smallbizmanager.backend.repository.SupplierPaymentRepository;
import com.smallbizmanager.backend.repository.SupplierRepository;
import com.smallbizmanager.backend.util.CodeGenerator;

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
    PurchaseOrderRepository purchaseOrderRepository;
    SupplierPaymentRepository supplierPaymentRepository;
    CodeGenerator codeGenerator;

    @Transactional(readOnly = true)
    public Page<SupplierResponse> getSuppliers(String search, SupplierStatus status, Pageable pageable){

        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";

        Page<Supplier> page = supplierRepository.getListSuppliers(keyword, status, pageable);

        List<Long> ids = page.map(Supplier::getId).toList();
        Map<Long, BigDecimal> orderDebts = ids.isEmpty()
                ? Map.of()
                : supplierRepository.findOrderDebtsBySupplierIds(ids, PaymentStatus.PAID, PurchaseOrderStatus.COMPLETED).stream()
                        .collect(Collectors.toMap(
                                row -> ((Number) row[0]).longValue(),
                                row -> (BigDecimal) row[1]));

        return page.map(supplier -> toResponse(supplier,
                supplier.getOpeningBalance().add(orderDebts.getOrDefault(supplier.getId(), BigDecimal.ZERO))));
    }

    @Transactional(readOnly = true)
    public Page<PurchaseOrderSummaryResponse> getPurchaseOrders(Long supplierId, Pageable pageable) {
        if (!supplierRepository.existsById(supplierId)) {
            throw new AppException("SUPPLIER_NOT_FOUND", "Không tìm thấy nhà cung cấp", HttpStatus.NOT_FOUND);
        }

        return purchaseOrderRepository.findBySupplier_Id(supplierId, pageable)
                .map(order -> new PurchaseOrderSummaryResponse(
                        order.getId(),
                        order.getCode(),
                        order.getDate(),
                        order.getStatus(),
                        order.getSubtotal(),
                        order.getTaxAmount(),
                        order.getTotalAmount(),
                        order.getPaidAmount(),
                        order.getPaymentStatus()));
    }

    @Transactional(readOnly = true)
    public Page<SupplierPaymentResponse> getPayments(Long supplierId, Pageable pageable) {
        if (!supplierRepository.existsById(supplierId)) {
            throw new AppException("SUPPLIER_NOT_FOUND", "Không tìm thấy nhà cung cấp", HttpStatus.NOT_FOUND);
        }

        return supplierPaymentRepository.findBySupplier_Id(supplierId, pageable)
                .map(payment -> new SupplierPaymentResponse(
                        payment.getId(),
                        payment.getCode(),
                        payment.getAmount(),
                        payment.getPaymentMethod(),
                        payment.getPaymentDate(),
                        payment.getNote()));
    }

    @Transactional 
    public SupplierResponse createSupplier(CreateSupplierRequest request){
        if (request.taxCode() != null && !request.taxCode().isBlank() && supplierRepository.existsByTaxCode(request.taxCode())) {
            throw new AppException("SUPPLIER_TAX_CODE_ALREADY_EXISTS", "Mã thuế nhà cung cấp đã tồn tại", HttpStatus.CONFLICT);
        }

        Supplier supplier = new Supplier();
        supplier.setCode(nextSupplierCode());
        supplier.setName(request.name().trim());
        supplier.setTaxCode(request.taxCode());
        supplier.setAddress(request.address());
        supplier.setPhone(request.phone());
        supplier.setEmail(request.email());
        supplier.setContactPerson(request.contactPerson());
        supplier.setPaymentTerm(request.paymentTerm());
        supplier.setOpeningBalance(request.openingBalance());

        Supplier savedSupplier;
        try {
            savedSupplier = supplierRepository.save(supplier);
        } catch (DataIntegrityViolationException ex) {
            String msg = String.valueOf(ex.getMessage()).toLowerCase();
            if (msg.contains("suppliers_tax_code_key")) {
                throw new AppException("SUPPLIER_TAX_CODE_ALREADY_EXISTS", "Mã thuế nhà cung cấp đã tồn tại", HttpStatus.CONFLICT);
            }
            throw new AppException("SUPPLIER_ALREADY_EXISTS", "Mã nhà cung cấp đã tồn tại", HttpStatus.CONFLICT);
        }

        return toResponse(savedSupplier, savedSupplier.getOpeningBalance());
    }

    @Transactional
    public SupplierResponse updateSupplier(Long id, UpdateSupplierRequest request) {
        Supplier supplier = supplierRepository.findById(id)
                .orElseThrow(() -> new AppException("SUPPLIER_NOT_FOUND", "Không tìm thấy nhà cung cấp", HttpStatus.NOT_FOUND));

        if (request.name() != null && !request.name().isBlank()) {
            supplier.setName(request.name().trim());
        }
        if (request.taxCode() != null && !request.taxCode().isBlank()
                && !request.taxCode().equals(supplier.getTaxCode())
                && supplierRepository.existsByTaxCodeAndIdNot(request.taxCode(), id)) {
            throw new AppException("SUPPLIER_TAX_CODE_ALREADY_EXISTS", "Mã thuế nhà cung cấp đã tồn tại", HttpStatus.CONFLICT);
        }
        if (request.taxCode() != null) {
            supplier.setTaxCode(request.taxCode().isBlank() ? null : request.taxCode());
        }
        if (request.address() != null) {
            supplier.setAddress(request.address().isBlank() ? null : request.address());
        }
        if (request.phone() != null) {
            supplier.setPhone(request.phone().isBlank() ? null : request.phone());
        }
        if (request.email() != null) {
            supplier.setEmail(request.email().isBlank() ? null : request.email());
        }
        if (request.contactPerson() != null) {
            supplier.setContactPerson(request.contactPerson().isBlank() ? null : request.contactPerson());
        }
        if (request.paymentTerm() != null) {
            supplier.setPaymentTerm(request.paymentTerm());
        }

        Supplier savedSupplier = supplierRepository.save(supplier);
        return toResponse(savedSupplier, computeDebt(savedSupplier));
    }

    private BigDecimal computeDebt(Supplier supplier) {
        BigDecimal orderDebt = supplierRepository.findOrderDebtsBySupplierIds(List.of(supplier.getId()), PaymentStatus.PAID, PurchaseOrderStatus.COMPLETED)
                .stream()
                .findFirst()
                .map(row -> (BigDecimal) row[1])
                .orElse(BigDecimal.ZERO);
        return supplier.getOpeningBalance().add(orderDebt);
    }

    // còn công nợ thì từ chối
    @Transactional
    public void lockSupplier(Long id) {
        Supplier supplier = supplierRepository.findById(id)
                .orElseThrow(() -> new AppException("SUPPLIER_NOT_FOUND", "Không tìm thấy nhà cung cấp", HttpStatus.NOT_FOUND));

        if (supplier.getStatus() == SupplierStatus.INACTIVE) {
            return;
        }

        if (computeDebt(supplier).compareTo(BigDecimal.ZERO) > 0) {
            throw new AppException("SUPPLIER_HAS_DEBT",  "Nhà cung cấp đang có công nợ, yêu cầu xử lý công nợ trước", HttpStatus.CONFLICT);
        }

        supplier.setStatus(SupplierStatus.INACTIVE);
        supplierRepository.save(supplier);
    }

    @Transactional
    public void unlockSupplier(Long id) {
        Supplier supplier = supplierRepository.findById(id)
                .orElseThrow(() -> new AppException("SUPPLIER_NOT_FOUND", "Không tìm thấy nhà cung cấp", HttpStatus.NOT_FOUND));
        
        if (supplier.getStatus() == SupplierStatus.ACTIVE) {
            return;
        }

        supplier.setStatus(SupplierStatus.ACTIVE);
        supplierRepository.save(supplier);
    }

    private String nextSupplierCode() {
        return codeGenerator.nextCode("supplier:seq", "NCC-",
                supplierRepository::findMaxCodeNumber, supplierRepository::existsByCode);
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
