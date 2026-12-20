package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.dto.AllocationPlan;
import com.smallbizmanager.backend.dto.request.CreateSupplierPaymentRequest;
import com.smallbizmanager.backend.dto.request.CreateSupplierRequest;
import com.smallbizmanager.backend.dto.request.PayOpeningBalanceRequest;
import com.smallbizmanager.backend.dto.request.UpdateSupplierRequest;
import com.smallbizmanager.backend.dto.response.OpeningPaymentResponse;
import com.smallbizmanager.backend.dto.response.PurchaseOrderSummaryResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtDetailItemResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtDetailResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.SupplierPaymentDetailResponse;
import com.smallbizmanager.backend.dto.response.SupplierPaymentResponse;
import com.smallbizmanager.backend.dto.response.SupplierResponse;
import com.smallbizmanager.backend.entity.PurchaseOrder;
import com.smallbizmanager.backend.entity.Supplier;
import com.smallbizmanager.backend.entity.SupplierPayment;
import com.smallbizmanager.backend.entity.SupplierPaymentAllocation;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.enums.AllocationMode;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.enums.SupplierPaymentKind;
import com.smallbizmanager.backend.enums.SupplierStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.PurchaseOrderRepository;
import com.smallbizmanager.backend.repository.SupplierPaymentAllocationRepository;
import com.smallbizmanager.backend.repository.SupplierPaymentRepository;
import com.smallbizmanager.backend.repository.SupplierRepository;
import com.smallbizmanager.backend.repository.UserRepository;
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
    SupplierPaymentAllocationRepository supplierPaymentAllocationRepository;
    CodeGenerator codeGenerator;
    UserRepository userRepository;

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
                        payment.getNote(),
                        payment.getKind()));
    }

    @Transactional(readOnly = true)
    public SupplierPaymentDetailResponse getSupplierPaymentDetail(Long paymentId) {
        SupplierPayment payment = supplierPaymentRepository.findById(paymentId)
                .orElseThrow(() -> new AppException("SUPPLIER_PAYMENT_NOT_FOUND", "Không tìm thấy phiếu chi", HttpStatus.NOT_FOUND));

        List<SupplierPaymentAllocation> allocations =
                supplierPaymentAllocationRepository.findByPaymentIdWithPurchaseOrder(paymentId);

        return toPaymentDetailResponse(payment, allocations);
    }

    @Transactional(readOnly = true)
    public Page<SupplierDebtSummaryResponse> getSuppliersWithDebt(String search, Pageable pageable) {
        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";

        return supplierRepository.findSuppliersWithDebt(
                keyword,
                PurchaseOrderStatus.COMPLETED.name(),
                PaymentStatus.PAID.name(),
                SupplierStatus.ACTIVE.name(),
                pageable)
            .map(proj -> new SupplierDebtSummaryResponse(
                    proj.getId(),
                    proj.getCode(),
                    proj.getName(),
                    proj.getTotalDebt(),
                    proj.getOverdueDebt(),
                    proj.getOpeningBalance(),
                    proj.getOrderDebt()));
    }

    @Transactional(readOnly = true)
    public SupplierDebtDetailResponse getSupplierDebtDetail(Long supplierId) {
        Supplier supplier = supplierRepository.findById(supplierId)
                .orElseThrow(() -> new AppException("SUPPLIER_NOT_FOUND", "Không tìm thấy nhà cung cấp", HttpStatus.NOT_FOUND));

        List<SupplierDebtDetailItemResponse> items = purchaseOrderRepository.findDebtPosBySupplier(
                supplierId,
                PurchaseOrderStatus.COMPLETED.name(),
                PaymentStatus.PAID.name())
            .stream()
            .map(proj -> {
                BigDecimal remaining = proj.getTotalAmount().subtract(proj.getPaidAmount());
                return new SupplierDebtDetailItemResponse(
                        proj.getId(),
                        proj.getCode(),
                        proj.getDate(),
                        proj.getDueDate(),
                        proj.getTotalAmount(),
                        proj.getPaidAmount(),
                        remaining);
            })
            .toList();

        BigDecimal orderDebt = items.stream()
                .map(SupplierDebtDetailItemResponse::remainingAmount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        return new SupplierDebtDetailResponse(
                supplier.getOpeningBalance(),
                items,
                supplier.getOpeningBalance().add(orderDebt));
    }

    @Transactional
    public SupplierPaymentDetailResponse createSupplierPayment(CreateSupplierPaymentRequest request, Long userId) {
        Supplier supplier = supplierRepository.findById(request.supplierId())
                .orElseThrow(() -> new AppException("SUPPLIER_NOT_FOUND", "Không tìm thấy nhà cung cấp", HttpStatus.NOT_FOUND));

        if (supplier.getStatus() != SupplierStatus.ACTIVE) {
            throw new AppException("SUPPLIER_LOCKED", "Nhà cung cấp đã bị khóa", HttpStatus.CONFLICT);
        }

        User createdBy = userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Tài khoản người dùng không tồn tại", HttpStatus.NOT_FOUND));

        LocalDate paymentDate = request.paymentDate() != null ? request.paymentDate() : LocalDate.now(BusinessClockConfig.ZONE);
        if (paymentDate.isAfter(LocalDate.now(BusinessClockConfig.ZONE))) {
            throw new AppException("INVALID_DATE", "Ngày trả không được là ngày tương lai", HttpStatus.BAD_REQUEST);
        }

        // api này chỉ trả nợ phiếu nhập — dư đầu kỳ trả ở api khác
        BigDecimal orderDebt = supplierRepository.findOrderDebtsBySupplierIds(
                        List.of(supplier.getId()), PaymentStatus.PAID, PurchaseOrderStatus.COMPLETED)
                .stream()
                .findFirst()
                .map(row -> (BigDecimal) row[1])
                .orElse(BigDecimal.ZERO);
        if (request.amount().compareTo(orderDebt) > 0) {
            throw new AppException("AMOUNT_EXCEEDS_DEBT", "Số tiền trả vượt quá công nợ phiếu nhập, phần dư đầu kỳ vui lòng trả ở mục trả nợ đầu kỳ", HttpStatus.BAD_REQUEST);
        }

        List<PurchaseOrder> debtPos = purchaseOrderRepository.findDebtPosBySupplierOrderByDateAsc(
                supplier.getId(),
                PurchaseOrderStatus.COMPLETED,
                PaymentStatus.PAID);

        if (debtPos.isEmpty()) {
            throw new AppException("NO_DEBT_TO_PAY", "Nhà cung cấp không có phiếu nhập cần thanh toán", HttpStatus.BAD_REQUEST);
        }

        // theo mode chọn
        List<AllocationPlan> allocations;
        if (request.mode() == AllocationMode.FIFO) {
            allocations = allocateFifo(debtPos, request.amount());
        } else {
            allocations = allocateManual(debtPos, request.allocations(), request.amount());
        }

        String paymentCode = codeGenerator.nextCodeWithDatePrefix(
                "supplier_payment:seq", "PC_",
                prefix -> supplierPaymentRepository.findMaxCodeNumberForDatePrefix(prefix),
                supplierPaymentRepository::existsByCode);

        SupplierPayment payment = new SupplierPayment();
        payment.setCode(paymentCode);
        payment.setSupplier(supplier);
        payment.setAmount(request.amount());
        payment.setPaymentMethod(request.paymentMethod());
        payment.setPaymentDate(paymentDate);
        payment.setNote(request.note());
        payment.setKind(SupplierPaymentKind.ORDER);
        payment.setCreatedBy(createdBy);

        SupplierPayment savedPayment = supplierPaymentRepository.save(payment);

        List<SupplierPaymentAllocation> allocationEntities = new ArrayList<>();
        for (AllocationPlan plan : allocations) {

            SupplierPaymentAllocation alloc = new SupplierPaymentAllocation();
            alloc.setPayment(savedPayment);
            alloc.setPurchaseOrder(plan.purchaseOrder());
            alloc.setAmount(plan.amount());
            allocationEntities.add(alloc);


            PurchaseOrder po = plan.purchaseOrder();
            po.setPaidAmount(po.getPaidAmount().add(plan.amount()));
            if (po.getPaidAmount().compareTo(po.getTotalAmount()) >= 0) {
                po.setPaymentStatus(PaymentStatus.PAID);
            } else {
                po.setPaymentStatus(PaymentStatus.PARTIAL);
            }
        }

        supplierPaymentAllocationRepository.saveAll(allocationEntities);
        purchaseOrderRepository.saveAll(debtPos);

        return toPaymentDetailResponse(savedPayment, allocationEntities);
    }

    private List<AllocationPlan> allocateFifo(List<PurchaseOrder> debtPos, BigDecimal amount) {
        List<AllocationPlan> plans = new ArrayList<>();
        BigDecimal remaining = amount;

        for (PurchaseOrder po : debtPos) {
            if (remaining.compareTo(BigDecimal.ZERO) <= 0) break;

            BigDecimal poRemaining = po.getTotalAmount().subtract(po.getPaidAmount());

            // chọn số tiền để trả phiếu
            // 1: còn lại > tiền phiếu cần -> trả đủ phiếu
            // 2: ngược lại thì trả = còn lại (trả 1 phần, phiếu sẽ là chưa trả hết)
            BigDecimal allocAmount = remaining.min(poRemaining);

            plans.add(new AllocationPlan(po, allocAmount));
            remaining = remaining.subtract(allocAmount);
        }

        if (remaining.compareTo(BigDecimal.ZERO) > 0) {
            throw new AppException("ALLOCATION_FAILED", "Không phân bổ được đủ số tiền", HttpStatus.BAD_REQUEST);
        }
        return plans;
    }

    private List<AllocationPlan> allocateManual(List<PurchaseOrder> debtPos, List<CreateSupplierPaymentRequest.AllocationItem> manualItems, BigDecimal totalAmount) {
        if (manualItems == null || manualItems.isEmpty()) {
            throw new AppException("INVALID_ALLOCATION", "Phân bổ thủ công yêu cầu ít nhất 1 dòng", HttpStatus.BAD_REQUEST);
        }

        Map<Long, PurchaseOrder> poMap = debtPos.stream()
                .collect(Collectors.toMap(
                    PurchaseOrder::getId,
                    Function.identity()));

        // nhóm các item cùng purchaseOrderId (tránh trùng)
        Map<Long, BigDecimal> grouped = manualItems.stream()
                .collect(Collectors.groupingBy(
                        CreateSupplierPaymentRequest.AllocationItem::purchaseOrderId,
                        Collectors.reducing(BigDecimal.ZERO,
                                CreateSupplierPaymentRequest.AllocationItem::amount,
                                BigDecimal::add)
                            )
                        );

        BigDecimal sumAlloc = BigDecimal.ZERO;
        List<AllocationPlan> plans = new ArrayList<>();

        for (Map.Entry<Long, BigDecimal> entry : grouped.entrySet()) {
            Long poId = entry.getKey();
            BigDecimal totalForPo = entry.getValue();

            PurchaseOrder purchaseOrder = poMap.get(poId);
            if (purchaseOrder == null) {
                throw new AppException("INVALID_ALLOCATION", "Phiếu nhập " + poId + " không thuộc công nợ nhà cung cấp này", HttpStatus.BAD_REQUEST);
            }

            BigDecimal poRemaining = purchaseOrder.getTotalAmount().subtract(purchaseOrder.getPaidAmount());
            if (totalForPo.compareTo(poRemaining) > 0) {
                throw new AppException("INVALID_ALLOCATION", "Tổng phân bổ cho phiếu " + purchaseOrder.getCode() + " (" + totalForPo + ") vượt quá số còn lại (" + poRemaining + ")", HttpStatus.BAD_REQUEST);
            }

            plans.add(new AllocationPlan(purchaseOrder, totalForPo));
            sumAlloc = sumAlloc.add(totalForPo);
        }

        if (sumAlloc.compareTo(totalAmount) != 0) {
            throw new AppException("INVALID_ALLOCATION", "Tổng phân bổ (" + sumAlloc + ") khác số tiền trả (" + totalAmount + ")", HttpStatus.BAD_REQUEST);
        }

        return plans;
    }

    @Transactional
    public OpeningPaymentResponse paidOpeningBalance(Long supplierId, PayOpeningBalanceRequest request, Long creatorId){
        Supplier supplier = supplierRepository.findByIdForUpdate(supplierId)
                    .orElseThrow(() -> new AppException("SUPPLIER_NOT_FOUND", "Nhà cung cấp không tồn tại", HttpStatus.NOT_FOUND));

        if (supplier.getStatus() != SupplierStatus.ACTIVE) {
            throw new AppException("SUPPLIER_LOCKED", "Nhà cung cấp đã bị khóa", HttpStatus.CONFLICT);
        }

        User createdBy = userRepository.findById(creatorId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Tài khoản người dùng không tồn tại", HttpStatus.NOT_FOUND));

        LocalDate paymentDate = request.paymentDate() != null ? request.paymentDate() : LocalDate.now(BusinessClockConfig.ZONE);
        if (paymentDate.isAfter(LocalDate.now(BusinessClockConfig.ZONE))) {
            throw new AppException("INVALID_DATE", "Ngày trả không được là ngày tương lai", HttpStatus.BAD_REQUEST);
        }

        if(request.amount().compareTo(supplier.getOpeningBalance()) > 0){
            throw new AppException("AMOUNT_TOO_MUCH", "Số tiền trả nhiều hơn so với công nợ ban đầu của nhà cung cấp", HttpStatus.BAD_REQUEST);
        }

        String paymentCode = codeGenerator.nextCodeWithDatePrefix(
                "supplier_payment:seq", "PC_",
                prefix -> supplierPaymentRepository.findMaxCodeNumberForDatePrefix(prefix),
                supplierPaymentRepository::existsByCode);

        SupplierPayment supplierPayment = new SupplierPayment();
        supplierPayment.setCode(paymentCode);
        supplierPayment.setSupplier(supplier);
        supplierPayment.setAmount(request.amount());
        supplierPayment.setPaymentMethod(request.paymentMethod());
        supplierPayment.setNote(request.note());
        supplierPayment.setPaymentDate(paymentDate);
        supplierPayment.setKind(SupplierPaymentKind.OPENING);
        supplierPayment.setCreatedBy(createdBy);
        SupplierPayment savedPayment = supplierPaymentRepository.save(supplierPayment);

        supplier.setOpeningBalance(supplier.getOpeningBalance().subtract(request.amount()));
        supplier.setUpdatedAt(Instant.now());
        Supplier savedSupplier =  supplierRepository.save(supplier);

        BigDecimal orderDebt = supplierRepository.findOrderDebtsBySupplierIds(
                        List.of(supplierId), PaymentStatus.PAID, PurchaseOrderStatus.COMPLETED)
                .stream()
                .findFirst()
                .map(row -> (BigDecimal) row[1])
                .orElse(BigDecimal.ZERO);
        BigDecimal remainingOpening = savedSupplier.getOpeningBalance();

        return new OpeningPaymentResponse(
                savedPayment.getId(),
                savedPayment.getCode(),
                savedPayment.getAmount(),
                savedPayment.getPaymentMethod(),
                savedPayment.getPaymentDate(),
                remainingOpening,
                orderDebt,
                remainingOpening.add(orderDebt));
    }

    private SupplierPaymentDetailResponse toPaymentDetailResponse(SupplierPayment payment, List<SupplierPaymentAllocation> allocations) {
        List<SupplierPaymentDetailResponse.AllocationDetail> allocDetails = allocations.stream()
                .map(a -> {
                    PurchaseOrder po = a.getPurchaseOrder();
                    return new SupplierPaymentDetailResponse.AllocationDetail(
                            po.getId(),
                            po.getCode(),
                            po.getDate(),
                            po.getTotalAmount(),
                            a.getAmount());
                })
                .toList();

        Supplier supplier = payment.getSupplier();

        return new SupplierPaymentDetailResponse(
                payment.getId(),
                payment.getCode(),
                supplier.getId(),
                supplier.getCode(),
                supplier.getName(),
                payment.getAmount(),
                payment.getPaymentMethod(),
                payment.getPaymentDate(),
                payment.getKind(),
                payment.getNote(),
                payment.getCreatedBy().getUsername(),
                payment.getCreatedAt(),
                allocDetails);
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
