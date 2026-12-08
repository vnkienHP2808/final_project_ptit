package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.CreateProductRequest;
import com.smallbizmanager.backend.dto.request.UpdateProductRequest;
import com.smallbizmanager.backend.dto.response.ProductDetailResponse;
import com.smallbizmanager.backend.dto.response.ProductImageResponse;
import com.smallbizmanager.backend.dto.response.ProductSumary;
import com.smallbizmanager.backend.dto.response.ProductVariantSumary;
import com.smallbizmanager.backend.entity.Attachment;
import com.smallbizmanager.backend.entity.Category;
import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.constant.AttachmentEntityType;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.enums.FileType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttachmentRepository;
import com.smallbizmanager.backend.repository.CategoryRepository;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class ProductService {

    static int MAX_IMAGES_PER_REQUEST = 10;

    ProductRepository productRepository;
    ProductVariantRepository productVariantRepository;
    CategoryRepository categoryRepository;
    TaxCategoryValidator taxCategoryValidator;
    AttachmentRepository attachmentRepository;
    AttachmentService attachmentService;
    // ngày Việt Nam (container chạy UTC); trùng ngày với kiểm tra lúc nhập sản phẩm từ file
    Clock businessClock;

    @Transactional(readOnly = true)
    public Page<ProductSumary> getProducts(String search, Long categoryId, Pageable pageable) {
        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";

        Page<Product> page = productRepository.searchProducts(keyword, categoryId, pageable);

        List<Long> ids = page.map(Product::getId).toList();
        Map<Long, Long> variantCounts = ids.isEmpty() 
                ? Map.of()
                : productVariantRepository.countVariantsByProductIds(ids).stream()
                        .collect(Collectors.toMap(
                                row -> ((Number) row[0]).longValue(),
                                row -> ((Number) row[1]).longValue()
                            )
                        );
        Map<Long, BigDecimal> stocks = ids.isEmpty() 
                ? Map.of()
                : productVariantRepository.findStockByProductIds(ids).stream()
                        .collect(Collectors.toMap(
                                row -> ((Number) row[0]).longValue(),
                                row -> (BigDecimal) row[1]
                            )
                        );

        // ảnh đại diện
        Map<Long, String> primaryImageKeys = ids.isEmpty()
                ? Map.of()
                : attachmentRepository.findByEntityTypeAndEntityIdIn(AttachmentEntityType.PRODUCT, ids).stream()
                        .filter(attachment -> Boolean.TRUE.equals(attachment.getIsPrimary()))
                        .collect(Collectors.toMap(
                                Attachment::getEntityId,
                                Attachment::getFileKey,
                                (first, second) -> first));

        return page.map(product -> toProductSummary(
                product,
                variantCounts.getOrDefault(product.getId(), 0L),
                stocks.getOrDefault(product.getId(), BigDecimal.ZERO),
                presignedUrlOrNull(primaryImageKeys.get(product.getId()))
            )
        );
    }

    @Transactional(readOnly = true)
    public ProductDetailResponse getProductDetail(Long id) {
        Product product = productRepository.findWithDetailsById(id)
                .orElseThrow(() -> new AppException("PRODUCT_NOT_FOUND", "Không tìm thấy sản phẩm", HttpStatus.NOT_FOUND));
        
        if (Boolean.TRUE.equals(product.getIsDeleted())) {
            throw new AppException("PRODUCT_NOT_FOUND", "Không tìm thấy sản phẩm", HttpStatus.NOT_FOUND);
        }

        List<ProductVariant> variants = productVariantRepository.findByProduct_IdAndIsDeletedFalse(id);
        List<Long> variantIds = variants.stream().map(ProductVariant::getId).toList();
        Map<Long, BigDecimal> stocks = variantIds.isEmpty() 
                ? Map.of()
                : productVariantRepository.findStockByVariantIds(variantIds).stream()
                        .collect(Collectors.toMap(
                                row -> ((Number) row[0]).longValue(),
                                row -> (BigDecimal) row[1]
                            )
                        );

        List<Attachment> attachments = attachmentRepository.findByEntityTypeAndEntityId(AttachmentEntityType.PRODUCT, id);
        String primaryKey = attachments.stream()
                .filter(attachment -> Boolean.TRUE.equals(attachment.getIsPrimary()))
                .map(Attachment::getFileKey)
                .findFirst()
                .orElse(null);

        ProductSumary summary = toProductSummary(
                product,
                (long) variants.size(),
                stocks.values()
                    .stream()
                    .reduce(BigDecimal.ZERO, BigDecimal::add),
                presignedUrlOrNull(primaryKey)
                );
                        
        List<ProductVariantSumary> variantSummaries = variants.stream()
                .map(variant -> toProductVariantSumary(variant, product.getUnit(), stocks.get(variant.getId())))
                .toList();

        return new ProductDetailResponse(summary, variantSummaries, toImageResponses(attachments));
    }

    @Transactional
    public ProductDetailResponse createProduct(CreateProductRequest request, List<MultipartFile> images, Long uploaderId){
        CreateProductRequest.CreateProduct productRequest = request.productRequest();

        Category category = null;
        if (productRequest.categoryId() != null) {
            category = categoryRepository.findById(productRequest.categoryId())
                    .orElseThrow(() -> new AppException("CATEGORY_NOT_FOUND", "Không tìm thấy nhóm sản phẩm", HttpStatus.NOT_FOUND));
        }
        TaxCategory taxCategory = taxCategoryValidator.requireEffectiveOn(productRequest.taxCategoryId(), LocalDate.now(businessClock));

        List<String> skus = request.createProductVariants().stream()
                .map(variant -> variant.sku().trim())
                .toList();
        if (new HashSet<>(skus).size() != skus.size()) {
            throw new AppException("SKU_DUPLICATED", "SKU biến thể bị trùng trong phiếu", HttpStatus.CONFLICT);
        }

        List<String> existedSkus = productVariantRepository.findBySkuIn(skus).stream()
                .map(ProductVariant::getSku)
                .toList();
        if (!existedSkus.isEmpty()) {
            throw new AppException("SKU_ALREADY_EXISTS", "SKU đã tồn tại: " + String.join(", ", existedSkus), HttpStatus.CONFLICT);
        }

        List<String> barcodes = request.createProductVariants().stream()
                .map(variant -> variant.barcode().trim())
                .toList();
        if (new HashSet<>(barcodes).size() != barcodes.size()) {
            throw new AppException("BARCODE_DUPLICATED", "Mã vạch bị trùng trong phiếu", HttpStatus.CONFLICT);
        }

        List<String> existedBarcodes = productVariantRepository.findByBarcodeIn(barcodes).stream()
                .map(ProductVariant::getBarcode)
                .toList();
        if (!existedBarcodes.isEmpty()) {
            throw new AppException("BARCODE_ALREADY_EXISTS", "Mã vạch đã tồn tại: " + String.join(", ", existedBarcodes), HttpStatus.CONFLICT);
        }

        Product product = new Product();
        product.setName(productRequest.name().trim());
        product.setDescription(productRequest.description());
        product.setCategory(category);
        product.setUnit(productRequest.unit().trim());
        product.setTaxCategory(taxCategory);
        Product savedProduct = productRepository.save(product);

        List<ProductVariant> variants = request.createProductVariants().stream()
                .map(item -> {
                    ProductVariant variant = new ProductVariant();
                    variant.setProduct(savedProduct);
                    variant.setSku(item.sku().trim());
                    variant.setBarcode(item.barcode().trim());
                    variant.setVariantName(item.variantName().trim());
                    variant.setAttributes(item.attributes());
                    variant.setCostPrice(item.costPrice());
                    variant.setSalePrice(item.salePrice());
                    variant.setMinimumStock(item.minimumStock() != null ? item.minimumStock() : BigDecimal.ZERO);
                    return variant;
                })
                .toList();
        List<ProductVariant> savedVariants = productVariantRepository.saveAll(variants);

        addProductImages(savedProduct.getId(), images, uploaderId);

        List<Attachment> attachments = attachmentRepository.findByEntityTypeAndEntityId(AttachmentEntityType.PRODUCT, savedProduct.getId());
        String primaryKey = attachments.stream()
                .filter(attachment -> Boolean.TRUE.equals(attachment.getIsPrimary()))
                .map(Attachment::getFileKey)
                .findFirst()
                .orElse(null);

        ProductSumary summary = toProductSummary(savedProduct, (long) savedVariants.size(), BigDecimal.ZERO, presignedUrlOrNull(primaryKey));
        List<ProductVariantSumary> variantSummaries = savedVariants.stream()
                .map(variant -> toProductVariantSumary(variant, savedProduct.getUnit(), BigDecimal.ZERO))
                .toList();

        return new ProductDetailResponse(summary, variantSummaries, toImageResponses(attachments));
    }

    @Transactional
    public ProductDetailResponse updateProduct(Long productId, UpdateProductRequest request, List<MultipartFile> newImages, Long uploaderId) {
        Product product = productRepository.findById(productId)
                .orElseThrow(() -> new AppException("PRODUCT_NOT_FOUND", "Không tìm thấy sản phẩm", HttpStatus.NOT_FOUND));
        if (Boolean.TRUE.equals(product.getIsDeleted())) {
            throw new AppException("PRODUCT_NOT_FOUND", "Không tìm thấy sản phẩm", HttpStatus.NOT_FOUND);
        }

        if (request.name() != null && !request.name().isBlank()) {
            product.setName(request.name().trim());
        }
        if (request.description() != null) {
            product.setDescription(request.description());
        }
        if (request.categoryId() != null) {
            Category category = categoryRepository.findById(request.categoryId())
                    .orElseThrow(() -> new AppException("CATEGORY_NOT_FOUND",  "Không tìm thấy nhóm sản phẩm", HttpStatus.NOT_FOUND));
            product.setCategory(category);
        }
        if (request.unit() != null && !request.unit().isBlank()) {
            product.setUnit(request.unit().trim());
        }
        if (request.taxCategoryId() != null) {
            TaxCategory taxCategory = taxCategoryValidator.requireEffectiveOn(request.taxCategoryId(), LocalDate.now(businessClock));
            product.setTaxCategory(taxCategory);
        }
        productRepository.save(product);

        List<ProductVariant> currentVariants = productVariantRepository.findActiveByProductIdForUpdate(productId);
        Map<Long, ProductVariant> currentById = currentVariants.stream()
                .collect(Collectors.toMap(
                        ProductVariant::getId, 
                        variant -> variant
                )
        );

        // chặn không xóa khi còn tồn kho 
        List<Long> deleteIds = request.deleteVariantIds() != null 
                        ? request.deleteVariantIds() 
                        : List.of();
        for (Long deleteId : deleteIds) {
            if (!currentById.containsKey(deleteId)) {
                throw new AppException("VARIANT_NOT_FOUND", "Biến thể không thuộc sản phẩm này: " + deleteId, HttpStatus.NOT_FOUND);
            }
        }
        if (!deleteIds.isEmpty()) {
            Map<Long, BigDecimal> deletingStocks = productVariantRepository
                    .findStockByVariantIds(deleteIds).stream()
                    .collect(Collectors.toMap(
                            row -> ((Number) row[0]).longValue(),
                            row -> (BigDecimal) row[1]));
            List<String> stockedSkus = deleteIds.stream()
                    .filter(id -> deletingStocks.getOrDefault(id, BigDecimal.ZERO).compareTo(BigDecimal.ZERO) > 0)
                    .map(id -> currentById.get(id).getSku())
                    .toList();
            if (!stockedSkus.isEmpty()) {
                throw new AppException("VARIANT_HAS_STOCK",
                        "Biến thể còn tồn kho, không thể xóa: " + String.join(", ", stockedSkus)
                                + " — hãy bán/xả hoặc chuyển kho hết trước",
                        HttpStatus.CONFLICT);
            }
        }

        List<UpdateProductRequest.VariantUpdate> updates = new ArrayList<>();
        List<UpdateProductRequest.VariantUpdate> inserts = new ArrayList<>();
        if (request.variants() != null) {
            for (UpdateProductRequest.VariantUpdate item : request.variants()) {
                (item.id() == null ? inserts : updates).add(item);
            }
        }
        for (UpdateProductRequest.VariantUpdate item : updates) {
            if (!currentById.containsKey(item.id())) {
                throw new AppException("VARIANT_NOT_FOUND",
                        "Biến thể không thuộc sản phẩm này: " + item.id(), HttpStatus.NOT_FOUND);
            }
        }
        Set<Long> updatingIds = updates.stream()
                .map(UpdateProductRequest.VariantUpdate::id)
                .collect(Collectors.toSet());

        Set<Long> conflictIds = new HashSet<>(deleteIds);
        conflictIds.retainAll(updatingIds);
        if (!conflictIds.isEmpty()) {
            throw new AppException("VARIANT_CONFLICT_OPERATION",
                    "Biến thể vừa xóa vừa sửa, hãy chọn một: " + conflictIds,
                    HttpStatus.BAD_REQUEST);
        }
        Map<Long, String> newSkusByVariantId = new HashMap<>();
        List<String> skusToCheck = new ArrayList<>();
        for (UpdateProductRequest.VariantUpdate item : updates) {
            String currentSku = currentById.get(item.id()).getSku();
            if (item.sku() != null && !item.sku().isBlank() && !item.sku().trim().equals(currentSku)) {
                newSkusByVariantId.put(item.id(), item.sku().trim());
                skusToCheck.add(item.sku().trim());
            }
        }
        List<String> newSkus = new ArrayList<>();
        for (UpdateProductRequest.VariantUpdate item : inserts) {
            if (item.sku() == null || item.sku().isBlank()) {
                throw new AppException("SKU_REQUIRED", "Biến thể mới phải có SKU", HttpStatus.BAD_REQUEST);
            }
            if (item.variantName() == null || item.variantName().isBlank()) {
                throw new AppException("VARIANT_NAME_REQUIRED",
                        "Biến thể mới phải có tên", HttpStatus.BAD_REQUEST);
            }
            newSkus.add(item.sku().trim());
        }
        skusToCheck.addAll(newSkus);
        if (new HashSet<>(skusToCheck).size() != skusToCheck.size()) {
            throw new AppException("SKU_DUPLICATED", "SKU biến thể bị trùng trong phiếu", HttpStatus.CONFLICT);
        }
        if (!skusToCheck.isEmpty()) {
            List<String> existedSkus = productVariantRepository.findBySkuIn(skusToCheck).stream()
                    .filter(variant -> !updatingIds.contains(variant.getId()))
                    .map(ProductVariant::getSku)
                    .toList();
            if (!existedSkus.isEmpty()) {
                throw new AppException("SKU_ALREADY_EXISTS",
                        "SKU đã tồn tại: " + String.join(", ", existedSkus), HttpStatus.CONFLICT);
            }
        }

        // Mã vạch đổi/thêm check trùng y hệt SKU (trừ chính các dòng đang sửa)
        Map<Long, String> newBarcodesByVariantId = new HashMap<>();
        List<String> barcodesToCheck = new ArrayList<>();
        for (UpdateProductRequest.VariantUpdate item : updates) {
            String currentBarcode = currentById.get(item.id()).getBarcode();
            if (item.barcode() != null && !item.barcode().trim().equals(currentBarcode)) {
                newBarcodesByVariantId.put(item.id(), item.barcode().trim());
                barcodesToCheck.add(item.barcode().trim());
            }
        }
        for (UpdateProductRequest.VariantUpdate item : inserts) {
            barcodesToCheck.add(item.barcode().trim());
        }
        if (new HashSet<>(barcodesToCheck).size() != barcodesToCheck.size()) {
            throw new AppException("BARCODE_DUPLICATED", "Mã vạch bị trùng trong phiếu", HttpStatus.CONFLICT);
        }
        if (!barcodesToCheck.isEmpty()) {
            List<String> existedBarcodes = productVariantRepository.findByBarcodeIn(barcodesToCheck).stream()
                    .filter(variant -> !updatingIds.contains(variant.getId()))
                    .map(ProductVariant::getBarcode)
                    .toList();
            if (!existedBarcodes.isEmpty()) {
                throw new AppException("BARCODE_ALREADY_EXISTS",
                        "Mã vạch đã tồn tại: " + String.join(", ", existedBarcodes), HttpStatus.CONFLICT);
            }
        }

        // Giá vốn là bình quân gia quyền, chỉ đổi khi nhập hàng hoặc nhận hàng trả lại.
        // Biến thể còn tồn thì không cho gõ tay, vì sẽ đổi giá trị của hàng đang có trong kho.
        // Gửi lại đúng giá hiện tại (form gửi cả dòng) thì vẫn được.
        List<Long> costChangeIds = updates.stream()
                .filter(item -> item.costPrice() != null
                        && item.costPrice().compareTo(currentById.get(item.id()).getCostPrice()) != 0)
                .map(UpdateProductRequest.VariantUpdate::id)
                .toList();
        if (!costChangeIds.isEmpty()) {
            Map<Long, BigDecimal> stocks = productVariantRepository
                    .findStockByVariantIds(costChangeIds).stream()
                    .collect(Collectors.toMap(
                            row -> ((Number) row[0]).longValue(),
                            row -> row[1] != null ? (BigDecimal) row[1] : BigDecimal.ZERO));
            List<String> lockedSkus = costChangeIds.stream()
                    .filter(id -> stocks.getOrDefault(id, BigDecimal.ZERO).compareTo(BigDecimal.ZERO) > 0)
                    .map(id -> currentById.get(id).getSku())
                    .toList();
            if (!lockedSkus.isEmpty()) {
                throw new AppException("COST_PRICE_LOCKED",
                        "Không sửa được giá vốn của biến thể còn tồn kho: " + String.join(", ", lockedSkus)
                                + " — giá vốn tự tính lại theo bình quân gia quyền khi nhập hàng",
                        HttpStatus.CONFLICT);
            }
        }

        // xóa mềm các dòng chỉ định, sửa dòng hiện có, thêm dòng mới
        for (Long deleteId : deleteIds) {
            currentById.get(deleteId).setIsDeleted(true);
        }
        for (UpdateProductRequest.VariantUpdate item : updates) {
            ProductVariant variant = currentById.get(item.id());
            if (newSkusByVariantId.containsKey(item.id())) {
                variant.setSku(newSkusByVariantId.get(item.id()));
            }
            if (item.barcode() != null) {
                variant.setBarcode(item.barcode().isBlank() ? null : item.barcode());
            }
            if (item.variantName() != null && !item.variantName().isBlank()) {
                variant.setVariantName(item.variantName().trim());
            }
            if (item.attributes() != null) {
                variant.setAttributes(item.attributes());
            }
            if (item.costPrice() != null) {
                variant.setCostPrice(item.costPrice());
            }
            if (item.salePrice() != null) {
                variant.setSalePrice(item.salePrice());
            }
            if (item.minimumStock() != null) {
                variant.setMinimumStock(item.minimumStock());
            }
        }
        List<ProductVariant> newVariants = inserts.stream()
                .map(item -> {
                    ProductVariant variant = new ProductVariant();
                    variant.setProduct(product);
                    variant.setSku(item.sku().trim());
                    variant.setBarcode(item.barcode().trim());
                    variant.setVariantName(item.variantName().trim());
                    variant.setAttributes(item.attributes());
                    variant.setCostPrice(item.costPrice() != null ? item.costPrice() : BigDecimal.ZERO);
                    variant.setSalePrice(item.salePrice() != null ? item.salePrice() : BigDecimal.ZERO);
                    variant.setMinimumStock(item.minimumStock() != null ? item.minimumStock() : BigDecimal.ZERO);
                    return variant;
                })
                .toList();
        productVariantRepository.saveAll(newVariants);

        // product luôn phải còn ít nhất 1 variant đang bán
        long remainingActive = currentVariants.size() - deleteIds.size() + newVariants.size();
        if (remainingActive < 1) {
            throw new AppException("PRODUCT_WITHOUT_VARIANT",
                    "Sản phẩm phải có ít nhất một biến thể đang bán", HttpStatus.BAD_REQUEST);
        }

        if (request.primaryImageId() != null
                && request.deleteImageIds() != null
                && request.deleteImageIds().contains(request.primaryImageId())) {
            throw new AppException("INVALID_IMAGE_REQUEST",
                    "Không thể vừa xóa vừa đặt làm đại diện cùng 1 ảnh: " + request.primaryImageId(),
                    HttpStatus.BAD_REQUEST);
        }
        // validate xóa trước khi upload
        List<Attachment> toDelete = resolveDeletableImages(productId, request.deleteImageIds());
        List<Attachment> uploaded = addProductImages(productId, newImages, uploaderId);
        try {
            deleteValidatedImages(productId, toDelete);
            if (request.primaryImageId() != null) {
                attachmentService.markPrimary(AttachmentEntityType.PRODUCT, productId, request.primaryImageId());
            }
        } catch (RuntimeException ex) {
            // Bù: xóa file mới vừa upload để khỏi mồ côi MinIO, rồi ném tiếp cho rollback row mới.
            // File cũ đã xóa thì rollback giữ row (dọn bằng job quét sau)
            attachmentService.removeObjectsByKeys(uploaded.stream().map(Attachment::getFileKey).toList());
            throw ex;
        }

        return getProductDetail(productId);
    }

    @Transactional
    public void deleteProduct(Long productId) {
        Product product = productRepository.findById(productId)
                .orElseThrow(() -> new AppException("PRODUCT_NOT_FOUND", "Không tìm thấy sản phẩm", HttpStatus.NOT_FOUND));
        if (Boolean.TRUE.equals(product.getIsDeleted())) {
            return;
        }

        List<ProductVariant> variants = productVariantRepository.findActiveByProductIdForUpdate(productId);
        List<Long> variantIds = variants.stream().map(ProductVariant::getId).toList();
        if (!variantIds.isEmpty()) {
            Map<Long, BigDecimal> stocks = productVariantRepository.findStockByVariantIds(variantIds).stream()
                    .collect(Collectors.toMap(
                            row -> ((Number) row[0]).longValue(),
                            row -> (BigDecimal) row[1]));
            List<String> stockedSkus = variants.stream()
                    .filter(variant -> stocks.getOrDefault(variant.getId(), BigDecimal.ZERO)
                            .compareTo(BigDecimal.ZERO) > 0)
                    .map(ProductVariant::getSku)
                    .toList();
            if (!stockedSkus.isEmpty()) {
                throw new AppException("PRODUCT_HAS_STOCK",
                        "Sản phẩm còn tồn kho, không thể xóa: " + String.join(", ", stockedSkus)
                                + ". Hãy bán/xả hoặc chuyển kho hết trước",
                        HttpStatus.CONFLICT);
            }
            variants.forEach(variant -> variant.setIsDeleted(true));
        }

        product.setIsDeleted(true);
        productRepository.save(product);
    }

    // lọc file rỗng/null khỏi danh sách upload
    private List<MultipartFile> nonEmptyFiles(List<MultipartFile> files) {
        if (files == null) {
            return List.of();
        }
        return files.stream()
                .filter(file -> file != null && !file.isEmpty())
                .toList();
    }

    // validate id xóa thuộc đúng product
    private List<Attachment> resolveDeletableImages(Long productId, List<Long> imageIds) {
        if (imageIds == null || imageIds.isEmpty()) {
            return List.of();
        }
        Map<Long, Attachment> byId = attachmentRepository.findByEntityTypeAndEntityId(AttachmentEntityType.PRODUCT, productId)
                .stream()
                .collect(Collectors.toMap(Attachment::getId, attachment -> attachment));

        return imageIds.stream()
                .filter(Objects::nonNull)
                .distinct()
                .map(imageId -> {
                    Attachment attachment = byId.get(imageId);
                    if (attachment == null) {
                        throw new AppException("ATTACHMENT_NOT_FOUND", "Không tìm thấy ảnh: " + imageId, HttpStatus.NOT_FOUND);
                    }
                    return attachment;
                })
                .toList();
    }

    // trả về danh sách attachment vừa upload (theo đúng thứ tự files) để caller quyết primary.
    private List<Attachment> addProductImages(Long productId, List<MultipartFile> files, Long uploaderId) {
        List<MultipartFile> validFiles = nonEmptyFiles(files);
        if (validFiles.size() > MAX_IMAGES_PER_REQUEST) {
            throw new AppException("TOO_MANY_IMAGES",
                    "Mỗi lần gửi tối đa " + MAX_IMAGES_PER_REQUEST + " ảnh", HttpStatus.BAD_REQUEST);
        }
        for (MultipartFile file : validFiles) {
            attachmentService.validate(file, true);
        }

        List<Attachment> uploaded = new ArrayList<>();
        if (validFiles.isEmpty()) {
            return uploaded;
        }
        boolean hasImage = attachmentRepository.findByEntityTypeAndEntityId(AttachmentEntityType.PRODUCT, productId)
                .stream()
                .anyMatch(attachment -> attachment.getFileType() == FileType.IMAGE);
        boolean firstPrimaryAssigned = hasImage;

        for (MultipartFile file : validFiles) {
            boolean primary = !firstPrimaryAssigned;
            uploaded.add(attachmentService.upload(file, AttachmentEntityType.PRODUCT, productId, uploaderId, primary, true));
            if (primary) {
                firstPrimaryAssigned = true;
            }
        }
        return uploaded;
    }

    private void deleteValidatedImages(Long productId, List<Attachment> targets) {
        if (targets.isEmpty()) {
            return;
        }
        List<Long> failedIds = attachmentService.deleteAttachments(targets);
        if (!failedIds.isEmpty()) {
            throw new AppException("FILE_DELETE_FAILED", "Xóa file thất bại, vui lòng thử lại: " + failedIds, HttpStatus.INTERNAL_SERVER_ERROR);
        }

        // gán lại ảnh đại diện nếu bị xóa
        List<Attachment> remaining = attachmentRepository.findByEntityTypeAndEntityId(AttachmentEntityType.PRODUCT, productId);
        boolean hasPrimary = remaining.stream()
                    .anyMatch(attachment -> Boolean.TRUE.equals(attachment.getIsPrimary()));
        if (!hasPrimary) {
            remaining.stream()
                    .filter(attachment -> attachment.getFileType() == FileType.IMAGE)
                    .min(Comparator.comparing(Attachment::getId))
                    .ifPresent(oldest -> {
                        attachmentService.markPrimary(AttachmentEntityType.PRODUCT, productId, oldest.getId());
                    });
        }
    }

    private List<ProductImageResponse> toImageResponses(List<Attachment> attachments) {
        return attachments.stream()
                .filter(attachment -> attachment.getFileType() == FileType.IMAGE)
                .map(attachment -> new ProductImageResponse(
                        attachment.getId(),
                        attachment.getFileName(),
                        presignedUrlOrNull(attachment.getFileKey()),
                        attachment.getIsPrimary(),
                        attachment.getFileSize()))
                .toList();
    }

    // presigned URL lỗi thì trả null
    private String presignedUrlOrNull(String fileKey) {
        if (fileKey == null) {
            return null;
        }
        try {
            return attachmentService.presignedUrl(fileKey);
        } catch (Exception ex) {
            log.error("Không tạo được imageUrl cho fileKey={}: {}", fileKey, ex.getMessage());
            return null;
        }
    }

    private ProductSumary toProductSummary(Product product, Long totalVariant, BigDecimal totalQuantity, String imageUrl) {
        return new ProductSumary(
                product.getId(),
                product.getName(),
                product.getDescription(),
                product.getUnit(),
                product.getCategory() != null ? product.getCategory().getId() : null,
                product.getCategory() != null ? product.getCategory().getName() : null,
                product.getTaxCategory() != null ? product.getTaxCategory().getId() : null,
                product.getTaxCategory() != null ? product.getTaxCategory().getName() : null,
                product.getTaxCategory() != null ? product.getTaxCategory().getRate() : null,
                totalVariant,
                totalQuantity,
                imageUrl);
    }

    private ProductVariantSumary toProductVariantSumary(ProductVariant variant, String unit, BigDecimal totalQuantity){
        return new ProductVariantSumary(
                variant.getId(),
                variant.getSku(),
                variant.getBarcode(),
                variant.getVariantName(),
                unit,
                variant.getAttributes(),
                variant.getCostPrice(),
                variant.getSalePrice(),
                variant.getMinimumStock(),
                totalQuantity);
    }
}
