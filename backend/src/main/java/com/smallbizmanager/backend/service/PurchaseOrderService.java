package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.ImportProductRequest;
import com.smallbizmanager.backend.dto.response.PurchaseOrderDetailResponse;
import com.smallbizmanager.backend.dto.response.PurchaseOrderListResponse;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.entity.PurchaseOrder;
import com.smallbizmanager.backend.entity.PurchaseOrderItem;
import com.smallbizmanager.backend.entity.StockMovement;
import com.smallbizmanager.backend.entity.Supplier;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.Warehouse;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.enums.StockMovementType;
import com.smallbizmanager.backend.enums.StockReferenceType;
import com.smallbizmanager.backend.enums.SupplierStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.PurchaseOrderItemRepository;
import com.smallbizmanager.backend.repository.PurchaseOrderRepository;
import com.smallbizmanager.backend.repository.StockMovementRepository;
import com.smallbizmanager.backend.repository.SupplierRepository;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.WarehouseRepository;
import com.smallbizmanager.backend.util.CodeGenerator;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class PurchaseOrderService {

    PurchaseOrderRepository purchaseOrderRepository;
    PurchaseOrderItemRepository purchaseOrderItemRepository;
    StockMovementRepository stockMovementRepository;
    SupplierRepository supplierRepository;
    WarehouseRepository warehouseRepository;
    ProductVariantRepository productVariantRepository;
    TaxCategoryRepository taxCategoryRepository;
    TaxCategoryValidator taxCategoryValidator;
    UserRepository userRepository;
    CodeGenerator codeGenerator;

    @Transactional(readOnly = true)
    public Page<PurchaseOrderListResponse> getListPurchaseOrder(Pageable pageable, Long supplierId, LocalDate date){

        Page<PurchaseOrder> page = purchaseOrderRepository.getListPurchaseOrder(supplierId, date, pageable);

        return page.map(po -> new PurchaseOrderListResponse(
            po.getId(),
            po.getSupplier().getName(),
            po.getWarehouse().getName(),
            po.getCode(),
            po.getSupplierInvoiceNo(),
            po.getDate(),
            po.getDueDate(),
            po.getPaidAmount(),
            po.getTotalAmount(),
            po.getPaymentStatus(),
            po.getStatus()
        ));
    }

    @Transactional(readOnly = true)
    public PurchaseOrderDetailResponse getDetailPurchaseOrder(Long id){
        PurchaseOrder order = purchaseOrderRepository.findWithDetailsById(id)
                .orElseThrow(() -> new AppException("PURCHASE_ORDER_NOT_FOUND", "Không tìm thấy phiếu nhập", HttpStatus.NOT_FOUND));

        List<PurchaseOrderItem> items = purchaseOrderItemRepository.findByPurchaseOrder_Id(order.getId());
        return toDetailResponse(order, items);
    }

    @Transactional
    public PurchaseOrderDetailResponse importProductFromSupplier(ImportProductRequest request, Long userId) {
        LocalDate date = request.date() != null ? request.date() : LocalDate.now();
        if (date.isAfter(LocalDate.now())) {
            throw new AppException("INVALID_IMPORT_DATE", "Ngày nhập hàng không được là ngày tương lai", HttpStatus.BAD_REQUEST);
        }

        User creator = userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));

        Supplier supplier = supplierRepository.findById(request.supplierId())
                .orElseThrow(() -> new AppException("SUPPLIER_NOT_FOUND", "Không tìm thấy nhà cung cấp", HttpStatus.NOT_FOUND));
        if (supplier.getStatus() != SupplierStatus.ACTIVE) {
            throw new AppException("SUPPLIER_LOCKED", "Nhà cung cấp đang bị khóa, không thể tạo phiếu", HttpStatus.CONFLICT);
        }

        Warehouse warehouse = request.warehouseId() != null
                ? warehouseRepository.findById(request.warehouseId())
                        .orElseThrow(() -> new AppException("WAREHOUSE_NOT_FOUND", "Không tìm thấy kho", HttpStatus.NOT_FOUND))
                : warehouseRepository.findByIsDefaultTrue()
                        .orElseThrow(() -> new AppException("NO_DEFAULT_WAREHOUSE",  "Vui lòng chọn kho nhập hàng", HttpStatus.BAD_REQUEST));

        List<Long> variantIds = request.items().stream().map(ImportProductRequest.Item::variantId).toList();
      
        boolean completed = !Boolean.TRUE.equals(request.draft());
        Map<Long, ProductVariant> variantsById = (completed
                ? productVariantRepository.findByIdInForUpdate(variantIds)
                : productVariantRepository.findAllById(variantIds))
                .stream()
                .collect(Collectors.toMap(
                        ProductVariant::getId,
                        variant -> variant
                        )
                );

        for (ImportProductRequest.Item item : request.items()) {
            ProductVariant variant = variantsById.get(item.variantId());
            if (variant == null || Boolean.TRUE.equals(variant.getIsDeleted())) {
                throw new AppException("VARIANT_NOT_FOUND", "Biến thể không tồn tại: " + item.variantId(), HttpStatus.NOT_FOUND);
            }
        }
        Map<Long, TaxCategory> taxById = taxCategoryRepository.findAllById(
                request.items().stream()
                        .map(ImportProductRequest.Item::taxCategoryId)
                        .distinct()
                        .toList())
                .stream()
                .collect(Collectors.toMap(
                        TaxCategory::getId,
                         tax -> tax
                        )
                    );

        // tính tiền 
        BigDecimal subtotal = BigDecimal.ZERO;
        BigDecimal totalTax = BigDecimal.ZERO;
        List<PurchaseOrderItem> items = new ArrayList<>();
        for (ImportProductRequest.Item item : request.items()) {
            // mức thuế phải hợp lệ tại ngày nhập
            TaxCategory tax = taxById.get(item.taxCategoryId());
            if (tax == null) {
                throw new AppException("TAX_CATEGORY_NOT_FOUND", "Không tìm thấy mức thuế", HttpStatus.NOT_FOUND);
            }
            taxCategoryValidator.requireEffective(tax, date);
            BigDecimal line = item.quantity().multiply(item.unitCost())
                    .setScale(2, RoundingMode.HALF_UP);
            BigDecimal lineTax = line.multiply(tax.getRate())
                    .divide(new BigDecimal("100"), 2, RoundingMode.HALF_UP);
            BigDecimal lineTotal = line.add(lineTax);
            subtotal = subtotal.add(line);
            totalTax = totalTax.add(lineTax);

            PurchaseOrderItem orderItem = new PurchaseOrderItem();
            orderItem.setVariant(variantsById.get(item.variantId()));
            orderItem.setQuantity(item.quantity());
            orderItem.setUnitCost(item.unitCost());
            orderItem.setTaxCategoryId(tax.getId());
            orderItem.setTaxRate(tax.getRate());
            orderItem.setTaxAmount(lineTax);
            orderItem.setLineTotal(lineTotal);
            items.add(orderItem);
        }

        String datePart = date.format(DateTimeFormatter.BASIC_ISO_DATE);
        String code = codeGenerator.nextCode(
                "po:seq:" + datePart,
                seq -> "PN_" + datePart + "_" + String.format("%03d", seq),
                () -> purchaseOrderRepository.findMaxSequenceForDatePrefix("PN_" + datePart + "_%"),
                purchaseOrderRepository::existsByCode);

        PurchaseOrder order = new PurchaseOrder();
        order.setSupplier(supplier);
        order.setWarehouse(warehouse);
        order.setCode(code);
        order.setSupplierInvoiceNo(request.supplierInvoiceNo());
        order.setNote(request.note());
        order.setDate(date);
        order.setDueDate(date.plusDays(paymentTermDays(supplier)));
        order.setPaidAmount(BigDecimal.ZERO);
        order.setPaymentStatus(PaymentStatus.UNPAID);
        order.setStatus(completed
                ? PurchaseOrderStatus.COMPLETED
                : PurchaseOrderStatus.DRAFT);
        order.setSubtotal(subtotal);
        order.setTaxAmount(totalTax);
        order.setTotalAmount(subtotal.add(totalTax));
        order.setCreatedBy(creator);
        PurchaseOrder savedOrder = purchaseOrderRepository.save(order);

        items.forEach(item -> item.setPurchaseOrder(savedOrder));
        List<PurchaseOrderItem> savedItems = purchaseOrderItemRepository.saveAll(items);

        if (order.getStatus() == PurchaseOrderStatus.COMPLETED) {
            // tồn cũ lấy theo kkho nhận hàng (không lấy tổng toàn hệ thống),
            // vì giá vốn bình quân phải đúng lô hàng cùng kho
            Map<Long, BigDecimal> currentStocks = productVariantRepository
                    .findStockByVariantIdsAndWarehouse(items.stream()
                            .map(item -> item.getVariant().getId()).toList(),
                            warehouse.getId()).stream()
                    .collect(Collectors.toMap(
                            row -> ((Number) row[0]).longValue(),
                            row -> (BigDecimal) row[1]));

            List<StockMovement> movements = new ArrayList<>();
            for (PurchaseOrderItem item : savedItems) {
                ProductVariant variant = item.getVariant();
                BigDecimal oldStock = currentStocks.getOrDefault(variant.getId(), BigDecimal.ZERO);
                BigDecimal newQuantity = oldStock.add(item.getQuantity());
                BigDecimal averageCost = newQuantity.compareTo(BigDecimal.ZERO) > 0
                        ? oldStock.multiply(variant.getCostPrice())
                                .add(item.getQuantity().multiply(item.getUnitCost()))
                                .divide(newQuantity, 2, RoundingMode.HALF_UP)
                        : item.getUnitCost();
                variant.setCostPrice(averageCost);

                StockMovement movement = new StockMovement();
                movement.setVariant(variant);
                movement.setWarehouse(warehouse);
                movement.setType(StockMovementType.IN);
                movement.setQuantity(item.getQuantity());
                movement.setReferenceType(StockReferenceType.PURCHASE_ORDER);
                movement.setReferenceId(savedOrder.getId());
                movement.setCreatedBy(creator);
                movements.add(movement);
            }
            stockMovementRepository.saveAll(movements);
        }

        return toDetailResponse(savedOrder, savedItems);
    }

    private PurchaseOrderDetailResponse toDetailResponse(PurchaseOrder order, List<PurchaseOrderItem> items) {
        return new PurchaseOrderDetailResponse(
                order.getId(),
                order.getCode(),
                order.getSupplier().getName(),
                order.getWarehouse().getName(),
                order.getSupplierInvoiceNo(),
                order.getDate(),
                order.getDueDate(),
                order.getStatus(),
                order.getSubtotal(),
                order.getTaxAmount(),
                order.getTotalAmount(),
                order.getNote(),
                items.stream()
                        .map(item -> new PurchaseOrderDetailResponse.PurchaseOrderItemResponse(
                                item.getVariant().getId(),
                                item.getVariant().getSku(),
                                item.getQuantity(),
                                item.getVariant().getProduct().getUnit(),
                                item.getUnitCost(),
                                item.getTaxRate(),
                                item.getTaxAmount(),
                                item.getLineTotal()))
                        .toList());
    }

    // số ngày công nợ
    private long paymentTermDays(Supplier supplier) {
        if (supplier.getPaymentTerm() == null) {
            return 0;
        }
        return switch (supplier.getPaymentTerm()) {
            case COD -> 0;
            case NET_30 -> 30;
            case NET_60 -> 60;
        };
    }
}
