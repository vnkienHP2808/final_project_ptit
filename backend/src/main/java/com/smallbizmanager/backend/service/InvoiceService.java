package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.config.LoyaltyProperties;
import com.smallbizmanager.backend.dto.CartLine;
import com.smallbizmanager.backend.dto.InvoiceItemCalc;
import com.smallbizmanager.backend.dto.ValidatedCart;
import com.smallbizmanager.backend.dto.request.CreateInvoiceRequest;
import com.smallbizmanager.backend.dto.request.InitTransferRequest;
import com.smallbizmanager.backend.dto.response.InitTransferResponse;
import com.smallbizmanager.backend.dto.response.InvoiceDetailResponse;
import com.smallbizmanager.backend.dto.response.InvoiceSummaryResponse;
import com.smallbizmanager.backend.dto.response.StockWarningResponse;
import com.smallbizmanager.backend.entity.CompanyInfo;
import com.smallbizmanager.backend.entity.Customer;
import com.smallbizmanager.backend.entity.CustomerGroupPolicy;
import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.entity.InvoiceItem;
import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.entity.StockMovement;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.Warehouse;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.enums.StockMovementType;
import com.smallbizmanager.backend.enums.StockReferenceType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;
import com.smallbizmanager.backend.repository.CustomerRepository;
import com.smallbizmanager.backend.repository.InvoiceItemRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.StockMovementRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.WarehouseRepository;
import com.smallbizmanager.backend.util.CodeGenerator;
import com.smallbizmanager.backend.util.VietQrUtil;

import jakarta.persistence.criteria.Predicate;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service 
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Slf4j
public class InvoiceService {
    
    public static final int TRANSFER_QR_TIMEOUT_MINUTES = 10;

    InvoiceRepository invoiceRepository;
    InvoiceItemRepository invoiceItemRepository;
    CustomerRepository customerRepository;
    ProductVariantRepository productVariantRepository;
    WarehouseRepository warehouseRepository;
    CompanyInfoRepository companyInfoRepository;
    UserRepository userRepository;
    StockMovementRepository stockMovementRepository;
    CodeGenerator codeGenerator;
    TaxCategoryValidator taxCategoryValidator;
    LoyaltyProperties loyalty;

    @Transactional
    public InvoiceDetailResponse createInvoiceCash(CreateInvoiceRequest request, Long creatorId) {

        List<CartLine> lines = request.items().stream()
                .map(item -> new CartLine(item.variantId(), item.quantity(), item.discountRate()))
                .toList();
        ValidatedCart cart = validateAndCalculate(request.warehouseId(), request.customerId(), lines);

        User creator = userRepository.findById(creatorId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));

        String invoiceCode = codeGenerator.nextCodeWithDatePrefix(
                "invoice:seq", "HD_",
                prefix -> invoiceRepository.findMaxCodeNumberForDatePrefix(prefix),
                invoiceRepository::existsByCode);

        Invoice invoice = new Invoice();
        invoice.setCode(invoiceCode);
        invoice.setCustomer(cart.customer());
        invoice.setWarehouse(cart.warehouse());
        invoice.setType(InvoiceType.SALE);
        invoice.setSubtotal(cart.subtotal());
        invoice.setDiscountAmount(cart.totalDiscount());
        invoice.setTaxAmount(cart.totalTax());
        invoice.setTotalAmount(cart.grandTotal());
        invoice.setPaymentMethod(PaymentMethod.CASH);
        invoice.setStatus(InvoiceStatus.COMPLETED);
        invoice.setCreatedBy(creator);

        Invoice savedInvoice = invoiceRepository.save(invoice);

        List<InvoiceItem> invoiceItems = buildInvoiceItems(savedInvoice, cart.itemCalcs());

        List<StockMovement> stockMovements = new ArrayList<>();
        for (InvoiceItemCalc calc : cart.itemCalcs()) {
            StockMovement movement = new StockMovement();
            movement.setVariant(calc.variant());
            movement.setWarehouse(cart.warehouse());
            movement.setType(StockMovementType.OUT);
            movement.setQuantity(calc.quantity().negate());
            movement.setReferenceType(StockReferenceType.INVOICE);
            movement.setReferenceId(savedInvoice.getId());
            movement.setNote("Bán hàng: " + savedInvoice.getCode());
            movement.setCreatedBy(creator);
            stockMovements.add(movement);
        }
        stockMovementRepository.saveAll(stockMovements);
        stockMovementRepository.flush();

        // báo vượt tồn
        Map<Long, BigDecimal> requestedByVariant = new LinkedHashMap<>();
        for (InvoiceItemCalc calc : cart.itemCalcs()) {
            requestedByVariant.merge(calc.variant().getId(), calc.quantity(), BigDecimal::add);
        }
        List<StockWarningResponse> stockWarnings = buildStockWarnings(cart.warehouse().getId(), cart.variantMap(), requestedByVariant);

        addEarnedPoints(savedInvoice);

        return toInvoiceDetailResponse(savedInvoice, invoiceItems, creator.getFullName(), stockWarnings);
    }

    @Transactional
    public InitTransferResponse initInvoiceTransfer(InitTransferRequest request, Long creatorId){
        CompanyInfo company = companyInfoRepository.findById(1L)
                .orElseThrow(() -> new AppException("COMPANY_NOT_FOUND", "Thông tin công ty không tồn tại", HttpStatus.NOT_FOUND));
        if (company.getBankBin() == null || company.getBankBin().isBlank()
                || company.getBankAccountNo() == null || company.getBankAccountNo().isBlank()) {
            throw new AppException("BANK_NOT_CONFIGURED", "Chưa cấu hình tài khoản nhận chuyển khoản", HttpStatus.CONFLICT);
        }

        List<CartLine> lines = request.items().stream()
                .map(item -> new CartLine(item.variantId(), item.quantity(), item.discountRate()))
                .toList();
        ValidatedCart cart = validateAndCalculate(request.warehouseId(), request.customerId(), lines);

        User creator = userRepository.findById(creatorId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));

        String invoiceCode = codeGenerator.nextCodeWithDatePrefix(
                "invoice:seq", "HD_",
                prefix -> invoiceRepository.findMaxCodeNumberForDatePrefix(prefix),
                invoiceRepository::existsByCode);

        Invoice invoice = new Invoice();
        invoice.setCode(invoiceCode);
        invoice.setCustomer(cart.customer());
        invoice.setWarehouse(cart.warehouse());
        invoice.setType(InvoiceType.SALE);
        invoice.setSubtotal(cart.subtotal());
        invoice.setDiscountAmount(cart.totalDiscount());
        invoice.setTaxAmount(cart.totalTax());
        invoice.setTotalAmount(cart.grandTotal());
        invoice.setPaymentMethod(PaymentMethod.TRANSFER);
        invoice.setStatus(InvoiceStatus.DRAFT);
        invoice.setCreatedBy(creator);

        Invoice savedInvoice = invoiceRepository.save(invoice);

        buildInvoiceItems(savedInvoice, cart.itemCalcs());

        // tạo QR
        String qrPayload = VietQrUtil.buildDynamicQr(company.getBankBin(), company.getBankAccountNo(), cart.grandTotal(), "SEVQR " + invoiceCode);

        Instant createdAt = savedInvoice.getCreatedAt() != null ? savedInvoice.getCreatedAt() : Instant.now();
        Instant expiresAt = createdAt.plus(Duration.ofMinutes(TRANSFER_QR_TIMEOUT_MINUTES));

        return new InitTransferResponse(
            savedInvoice.getId(),
            invoiceCode,
            qrPayload,
            cart.grandTotal(),
            cart.grandTotal(),
            "SEVQR " + invoiceCode,
            expiresAt);
    }

    @Transactional
    public InvoiceDetailResponse confirmInvoiceTransfer(Long invoiceId, Long userId){
        return confirmTransfer(invoiceId, userId);
    }

    // Gán tay giao dịch ngân hàng vào đơn nháp: giao dịch DB riêng, để lỗi xác nhận không kéo rollback
    // trạng thái NEEDS_REFUND mà BankTransactionService ghi lại (cùng cách autoConfirmTransfer của webhook)
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public InvoiceDetailResponse confirmTransferForBankTransaction(Long invoiceId, Long userId){
        return confirmTransfer(invoiceId, userId);
    }

    private InvoiceDetailResponse confirmTransfer(Long invoiceId, Long userId){
        Invoice invoice = lockTransferDraft(invoiceId, true);

        User user = userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));

        return completeTransferInvoice(invoice, user);
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public InvoiceDetailResponse autoConfirmTransfer(Long invoiceId) {
        Invoice invoice = lockTransferDraft(invoiceId, false);
        return completeTransferInvoice(invoice, invoice.getCreatedBy());
    }

    private Invoice lockTransferDraft(Long invoiceId, boolean enforceQrExpiry) {
        Invoice invoice = invoiceRepository.findByIdForUpdate(invoiceId)
                .orElseThrow(() -> new AppException("INVOICE_NOT_FOUND", "Hóa đơn không tồn tại", HttpStatus.NOT_FOUND));

        if(invoice.getPaymentMethod() != PaymentMethod.TRANSFER){
            throw new AppException("INVOICE_BAD_REQUEST", "Hóa đơn không hợp lệ", HttpStatus.BAD_REQUEST);
        }

        if(invoice.getStatus() != InvoiceStatus.DRAFT){
            throw new AppException("STATUS_NOT_CORRECT", "Hóa đơn đã được xử lý trước đó", HttpStatus.CONFLICT);
        }

        if(enforceQrExpiry){
            Instant expiresAt = invoice.getCreatedAt().plus(Duration.ofMinutes(TRANSFER_QR_TIMEOUT_MINUTES));
            if(Instant.now().isAfter(expiresAt)){
                throw new AppException("INVOICE_EXPIRED", "QR đã hết hạn, vui lòng tạo đơn mới", HttpStatus.BAD_REQUEST);
            }
        }

        return invoice;
    }

    private InvoiceDetailResponse completeTransferInvoice(Invoice invoice, User user) {
        invoice.setStatus(InvoiceStatus.COMPLETED);
        invoiceRepository.save(invoice);

        List<InvoiceItem> items = invoiceItemRepository.findByInvoice_Id(invoice.getId());

        List<StockMovement> stockMovements = new ArrayList<>();
        for (InvoiceItem item : items) {
            StockMovement movement = new StockMovement();
            movement.setVariant(item.getVariant());
            movement.setWarehouse(invoice.getWarehouse());
            movement.setType(StockMovementType.OUT);
            movement.setQuantity(item.getQuantity().negate());
            movement.setReferenceType(StockReferenceType.INVOICE);
            movement.setReferenceId(invoice.getId());
            movement.setNote("Bán hàng: " + invoice.getCode());
            movement.setCreatedBy(user);
            stockMovements.add(movement);
        }
        stockMovementRepository.saveAll(stockMovements);
        stockMovementRepository.flush();

        // báo vượt tồn
        Map<Long, ProductVariant> variantMap = new LinkedHashMap<>();
        Map<Long, BigDecimal> requestedByVariant = new LinkedHashMap<>();
        for (InvoiceItem item : items) {
            Long variantId = item.getVariant().getId();
            variantMap.putIfAbsent(variantId, item.getVariant());
            requestedByVariant.merge(variantId, item.getQuantity(), BigDecimal::add);
        }
        List<StockWarningResponse> stockWarnings = buildStockWarnings(invoice.getWarehouse().getId(), variantMap, requestedByVariant);

        addEarnedPoints(invoice);

        return toInvoiceDetailResponse(
            invoice,
            items,
            user.getFullName(),
            stockWarnings);
    }

    // cộng điểm khi hóa đơn bán hoàn tất (tiền mặt lúc tạo, chuyển khoản lúc xác nhận)
    private void addEarnedPoints(Invoice invoice) {
        int earned = loyalty.pointsFor(invoice);
        if (earned > 0) {
            customerRepository.addPoints(invoice.getCustomer().getId(), earned);
        }
    }

    @Transactional 
    public void cancelInvoiceTransfer(Long invoiceId){
        Invoice invoice = invoiceRepository.findByIdForUpdate(invoiceId)
                .orElseThrow(() -> new AppException("INVOICE_NOT_FOUND", "Hóa đơn không tồn tại", HttpStatus.NOT_FOUND));
        
        if(invoice.getPaymentMethod() != PaymentMethod.TRANSFER){
            throw new AppException("INVOICE_BAD_REQUEST", "Hóa đơn không hợp lệ", HttpStatus.BAD_REQUEST);
        }

        if(invoice.getStatus() != InvoiceStatus.DRAFT){
            throw new AppException("STATUS_NOT_CORRECT", "Chỉ được hủy đơn đang chờ thanh toán", HttpStatus.CONFLICT);
        }

        invoice.setStatus(InvoiceStatus.CANCELLED);
        invoiceRepository.save(invoice);
    }

    @Transactional(readOnly = true)
    public Page<InvoiceSummaryResponse> getInvoices(
            Instant from,
            Instant to,
            Long customerId,
            PaymentMethod paymentMethod,
            Pageable pageable) {
        Specification<Invoice> specification = (root, query, criteriaBuilder) -> {
            List<Predicate> predicates = new ArrayList<>();

            if (from != null) {
                predicates.add(criteriaBuilder.greaterThanOrEqualTo(root.get("createdAt"), from));
            }
            if (to != null) {
                predicates.add(criteriaBuilder.lessThan(root.get("createdAt"), to));
            }
            if (customerId != null) {
                predicates.add(criteriaBuilder.equal(root.get("customer").get("id"), customerId));
            }
            if (paymentMethod != null) {
                predicates.add(criteriaBuilder.equal(root.get("paymentMethod"), paymentMethod));
            }

            return criteriaBuilder.and(predicates.toArray(Predicate[]::new));
        };

        // Giữ nguyên thứ tự mới nhất trước như query cũ, tránh lỗi PostgreSQL
        // không xác định được kiểu của tham số khi truyền null vào "? IS NULL".
        Pageable sortedPageable = PageRequest.of(
                pageable.getPageNumber(),
                pageable.getPageSize(),
                Sort.by(Sort.Direction.DESC, "createdAt"));
        Page<Invoice> page = invoiceRepository.findAll(specification, sortedPageable);
        return page.map(this::toSummaryResponse);
    }

    @Transactional(readOnly = true)
    public InvoiceDetailResponse getInvoiceById(Long id) {
        Invoice invoice = invoiceRepository.findById(id)
                .orElseThrow(() -> new AppException("INVOICE_NOT_FOUND", "Hóa đơn không tồn tại", HttpStatus.NOT_FOUND));
        List<InvoiceItem> items = invoiceItemRepository.findByInvoice_Id(invoice.getId());
        String creatorName = invoice.getCreatedBy() != null ? invoice.getCreatedBy().getFullName() : null;
        return toInvoiceDetailResponse(
                invoice,
                items,
                creatorName,
                List.of());
    }

    private InvoiceSummaryResponse toSummaryResponse(Invoice invoice) {
        return new InvoiceSummaryResponse(
                invoice.getId(),
                invoice.getCode(),
                invoice.getCustomer() != null ? invoice.getCustomer().getName() : "Khách lẻ",
                invoice.getCustomer() != null ? invoice.getCustomer().getPhone() : null,
                invoice.getWarehouse().getName(),
                invoice.getType(),
                invoice.getPaymentMethod(),
                invoice.getSubtotal(),
                invoice.getDiscountAmount(),
                invoice.getTaxAmount(),
                invoice.getTotalAmount(),
                invoice.getStatus(),
                invoice.getCreatedAt(),
                invoice.getCreatedBy() != null ? invoice.getCreatedBy().getFullName() : null
        );
    }

    // tách logic validate (kho, k.hàng, biến thể, số lượng), tính tiền + cảnh báo tồn
    private ValidatedCart validateAndCalculate(Long warehouseId, Long customerId, List<CartLine> lines) {
        Warehouse warehouse = warehouseRepository.findById(warehouseId)
                .orElseThrow(() -> new AppException("WAREHOUSE_NOT_FOUND", "Kho không tồn tại", HttpStatus.NOT_FOUND));

        Customer customer = null;
        CustomerGroupPolicy customerGroupPolicy = null;
        if (customerId != null) {
            customer = customerRepository.findById(customerId)
                    .orElseThrow(() -> new AppException("CUSTOMER_NOT_FOUND", "Khách hàng không tồn tại", HttpStatus.NOT_FOUND));

            if (Boolean.TRUE.equals(customer.getIsDeleted())) {
                throw new AppException("CUSTOMER_DELETED", "Khách hàng không tồn tại", HttpStatus.BAD_REQUEST);
            }

            customerGroupPolicy = customer.getCustomerGroupPolicy();
        }

        List<Long> variantIds = lines.stream()
                .map(CartLine::variantId)
                .distinct()
                .toList();

        List<ProductVariant> variants = productVariantRepository.findByIdIn(variantIds);
        if (variants.size() != variantIds.size()) {
            throw new AppException("VARIANT_NOT_FOUND", "Một hoặc nhiều biến thể sản phẩm không tồn tại", HttpStatus.NOT_FOUND);
        }

        for (ProductVariant variant : variants) {
            Product product = variant.getProduct();
            if (product == null) {
                throw new AppException("PRODUCT_NOT_FOUND", "Biến thể " + variant.getVariantName() + " thiếu sản phẩm gốc", HttpStatus.BAD_REQUEST);
            }
        }

        Map<Long, ProductVariant> variantMap = variants.stream()
                .collect(Collectors.toMap(
                    ProductVariant::getId,
                     v -> v));

        for (CartLine line : lines) {
            ProductVariant variant = variantMap.get(line.variantId());

            if (Boolean.TRUE.equals(variant.getIsDeleted())) {
                throw new AppException("VARIANT_DELETED", "Sản phẩm " + variant.getVariantName() + " đã ngừng bán", HttpStatus.BAD_REQUEST);
            }
            
            if (Boolean.TRUE.equals(variant.getProduct().getIsDeleted())) {
                throw new AppException("PRODUCT_DELETED", "Sản phẩm " + variant.getProduct().getName() + " đã ngừng bán", HttpStatus.BAD_REQUEST);
            }
            
            if (line.quantity() == null || line.quantity().compareTo(BigDecimal.ZERO) <= 0) {
                throw new AppException("INVALID_QUANTITY", "Số lượng phải lớn hơn 0", HttpStatus.BAD_REQUEST);
            }
        }

        // tính tiền 
        List<InvoiceItemCalc> itemCalcs = new ArrayList<>();
        BigDecimal subtotal = BigDecimal.ZERO;
        BigDecimal totalDiscount = BigDecimal.ZERO;
        BigDecimal totalTax = BigDecimal.ZERO;

        for (CartLine line : lines) {
            InvoiceItemCalc calc = calculateLineItem(line.variantId(), line.quantity(), line.discountRate(), variantMap, customerGroupPolicy);
            itemCalcs.add(calc);
            subtotal = subtotal.add(calc.lineSubtotal());
            totalDiscount = totalDiscount.add(calc.lineDiscount());
            totalTax = totalTax.add(calc.lineTax());
        }

        BigDecimal grandTotal = subtotal.subtract(totalDiscount).add(totalTax);

        return new ValidatedCart(warehouse, customer, variantMap, itemCalcs,
                subtotal, totalDiscount, totalTax, grandTotal);
    }

    private List<StockWarningResponse> buildStockWarnings(
            Long warehouseId,
            Map<Long, ProductVariant> variantMap,
            Map<Long, BigDecimal> requestedByVariant) {

        if (requestedByVariant.isEmpty()) {
            return List.of();
        }

        Map<Long, BigDecimal> remainingStockMap = productVariantRepository
                .findStockByVariantIdsAndWarehouse(List.copyOf(requestedByVariant.keySet()), warehouseId)
                .stream()
                .collect(Collectors.toMap(
                        row -> ((Number) row[0]).longValue(),
                        row -> row[1] != null ? (BigDecimal) row[1] : BigDecimal.ZERO
                ));

        List<StockWarningResponse> warnings = new ArrayList<>();
        for (Map.Entry<Long, BigDecimal> entry : requestedByVariant.entrySet()) {
            BigDecimal remainingStock = remainingStockMap.getOrDefault(entry.getKey(), BigDecimal.ZERO);

            if (remainingStock.signum() < 0) {
                ProductVariant variant = variantMap.get(entry.getKey());
                warnings.add(new StockWarningResponse(
                        variant.getId(),
                        variant.getSku(),
                        variant.getVariantName(),
                        remainingStock
                ));
            }
        }
        return warnings;
    }

    private List<InvoiceItem> buildInvoiceItems(Invoice invoice, List<InvoiceItemCalc> itemCalcs) {
        List<InvoiceItem> invoiceItems = new ArrayList<>();
        for (InvoiceItemCalc calc : itemCalcs) {
            InvoiceItem item = new InvoiceItem();
            item.setInvoice(invoice);
            item.setVariant(calc.variant());
            item.setQuantity(calc.quantity());
            item.setUnitPrice(calc.unitPrice());
            item.setDiscountRate(calc.discountRate());
            item.setDiscountAmount(calc.discountAmount());
            item.setTaxCategoryId(calc.taxCategoryId());
            item.setTaxRate(calc.taxRate());
            item.setTaxAmount(calc.lineTax());
            item.setLineTotal(calc.lineTotal());
            invoiceItems.add(item);
        }
        return invoiceItemRepository.saveAll(invoiceItems);
    }

    private InvoiceItemCalc calculateLineItem(
            Long variantId,
            BigDecimal quantity,
            BigDecimal discountRate,
            Map<Long, ProductVariant> variantMap,
            CustomerGroupPolicy groupPolicy) {

        ProductVariant variant = variantMap.get(variantId);
        BigDecimal unitPrice = variant.getSalePrice();
        
        //  product -> mức 0% mặc định (thuế suất áp cho NGÀY bán)
        TaxCategory taxCategory = resolveTaxCategory(variant, LocalDate.now(BusinessClockConfig.ZONE));
        BigDecimal taxRate = taxCategory.getRate()
                .divide(BigDecimal.valueOf(100), 4, RoundingMode.HALF_UP);

        // tìm giới hạn chiết khấu: product, category, group, 50%
        BigDecimal maxDiscount = BigDecimal.valueOf(50);
        if (variant.getProduct().getMaxDiscountRate() != null) {
            maxDiscount = maxDiscount.min(variant.getProduct().getMaxDiscountRate());
        }
        if (variant.getProduct().getCategory() != null && variant.getProduct().getCategory().getMaxDiscountRate() != null) {
            maxDiscount = maxDiscount.min(variant.getProduct().getCategory().getMaxDiscountRate());
        }
        if (groupPolicy != null && groupPolicy.getMaxDiscountRate() != null) {
            maxDiscount = maxDiscount.min(groupPolicy.getMaxDiscountRate());
        }

        // xác định chiết khấu: nhập > nhóm > 0
        BigDecimal effectiveDiscountRate = BigDecimal.ZERO;

        if (discountRate != null) {
            effectiveDiscountRate = discountRate;
        } else if (groupPolicy != null && groupPolicy.getDefaultDiscountRate() != null
                && groupPolicy.getDefaultDiscountRate().compareTo(BigDecimal.ZERO) > 0) {
            effectiveDiscountRate = groupPolicy.getDefaultDiscountRate();
        }

        if (effectiveDiscountRate.compareTo(maxDiscount) > 0) {
            throw new AppException("DISCOUNT_EXCEED_MAX",
                    "Chiết khấu " + effectiveDiscountRate + "% vượt quá trần cho phép " + maxDiscount + "%",
                    HttpStatus.BAD_REQUEST);
        }

        // tính tiền theo chiết khấu %
        BigDecimal lineSubtotal = unitPrice.multiply(quantity).setScale(0, RoundingMode.HALF_UP);
        BigDecimal discountPercent = effectiveDiscountRate.divide(BigDecimal.valueOf(100), 4, RoundingMode.HALF_UP);
        BigDecimal lineDiscount = lineSubtotal.multiply(discountPercent)
                .setScale(0, RoundingMode.HALF_UP);

        // tiền còn lại theo theo thuế
        BigDecimal lineTaxable = lineSubtotal.subtract(lineDiscount);
        BigDecimal lineTax = lineTaxable.multiply(taxRate).setScale(0, RoundingMode.HALF_UP);
        BigDecimal lineTotal = lineTaxable.add(lineTax);

        return new InvoiceItemCalc(
                variant,
                quantity,
                unitPrice,
                effectiveDiscountRate,
                lineDiscount,
                taxCategory.getId(),
                taxCategory.getRate(),
                lineSubtotal,
                lineDiscount,
                lineTax,
                lineTotal
        );
    }

    private TaxCategory resolveTaxCategory(ProductVariant variant, LocalDate date) {
        Product product = variant.getProduct();
        if (product != null && product.getTaxCategory() != null) {
            TaxCategory assigned = product.getTaxCategory();
            // sản phẩm đang gán mức thuế nhưng mức đó không áp dụng được cho ngày bán
            // → chặn để chủ shop gán lại mức hợp lệ (chứa snapshot tax_rate sẽ không sai)
            taxCategoryValidator.requireEffective(assigned, date);
            return assigned;
        }
        return taxCategoryValidator.findDefaultZeroRate(date);
    }

    private InvoiceDetailResponse toInvoiceDetailResponse(
            Invoice invoice,
            List<InvoiceItem> invoiceItems,
            String creatorName,
            List<StockWarningResponse> stockWarnings) {

        List<InvoiceDetailResponse.InvoiceItemDetailResponse> itemResponses = invoiceItems.stream()
                .map(item -> new InvoiceDetailResponse.InvoiceItemDetailResponse(
                        item.getVariant().getId(),
                        item.getVariant().getSku(),
                        item.getVariant().getVariantName(),
                        item.getQuantity(),
                        item.getUnitPrice(),
                        item.getDiscountRate(),
                        item.getDiscountAmount(),
                        item.getTaxRate(),
                        item.getTaxAmount(),
                        item.getLineTotal()))
                .toList();

        return new InvoiceDetailResponse(
                invoice.getId(),
                invoice.getCode(),
                invoice.getType(),
                invoice.getCustomer() != null ? invoice.getCustomer().getName() : "Khách lẻ",
                invoice.getCustomer() != null ? invoice.getCustomer().getPhone() : null,
                invoice.getWarehouse().getName(),
                invoice.getSubtotal(),
                invoice.getDiscountAmount(),
                invoice.getTaxAmount(),
                invoice.getTotalAmount(),
                invoice.getPaymentMethod(),
                invoice.getStatus().name(),
                invoice.getCreatedAt().atZone(ZoneId.systemDefault()).toLocalDateTime(),
                creatorName,
                loyalty.pointsFor(invoice),
                itemResponses,
                stockWarnings
        );
    }
}