package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.Clock;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.CreateStocktakeRequest;
import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.dto.request.RejectStocktakeRequest;
import com.smallbizmanager.backend.dto.request.UpdateStocktakeItemsRequest;
import com.smallbizmanager.backend.dto.response.StocktakeDetailResponse;
import com.smallbizmanager.backend.dto.response.StocktakeResponse;
import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.entity.StockMovement;
import com.smallbizmanager.backend.entity.Stocktake;
import com.smallbizmanager.backend.entity.StocktakeItem;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.Warehouse;
import com.smallbizmanager.backend.enums.StockMovementType;
import com.smallbizmanager.backend.enums.StockReferenceType;
import com.smallbizmanager.backend.enums.StocktakeStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.StockMovementRepository;
import com.smallbizmanager.backend.repository.StocktakeItemRepository;
import com.smallbizmanager.backend.repository.StocktakeRepository;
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
public class StocktakeService {

    StocktakeRepository stocktakeRepository;
    WarehouseRepository warehouseRepository;
    UserRepository userRepository;
    CodeGenerator codeGenerator;
    ProductVariantRepository productVariantRepository;
    StocktakeItemRepository stocktakeItemRepository;
    StockMovementRepository stockMovementRepository;
    Clock businessClock;

    @Transactional(readOnly = true)
    public Page<StocktakeResponse> getStocktakes(Long warehouseId, StocktakeStatus status, Pageable pageable){

        Page<Stocktake> page = stocktakeRepository.getListStocktakes(warehouseId, status, pageable);

        return page.map(stocktake -> toStocktakeResponse(stocktake));
        
    }

    @Transactional
    public StocktakeDetailResponse createStocktake(CreateStocktakeRequest request, Long createdById){
        if (request.stocktakeDate().isAfter(LocalDate.now(businessClock.withZone(BusinessClockConfig.ZONE)))) {
            throw new AppException("DATE_NOT_ACCEPTABLE", "Ngày kiểm kê không được là ngày tương lai", HttpStatus.BAD_REQUEST);
        }

        Warehouse warehouse = warehouseRepository.findById(request.warehouseId())
                .orElseThrow(() -> new AppException("WAREHOUSE_NOT_FOUND", "Kho không tồn tại", HttpStatus.NOT_FOUND));
        User creator = userRepository.findById(createdById)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));

        String datePart = request.stocktakeDate().format(DateTimeFormatter.BASIC_ISO_DATE);
        String code = codeGenerator.nextCode(
                "st:seq:" + datePart,
                seq -> "KK_" + datePart + "_" + String.format("%03d", seq),
                () -> stocktakeRepository.findMaxSequenceForDatePrefix("KK_" + datePart + "_%"),
                stocktakeRepository::existsByCode);

        Stocktake stocktake = new Stocktake();
        stocktake.setCode(code);
        stocktake.setWarehouse(warehouse);
        stocktake.setStocktakeDate(request.stocktakeDate());
        stocktake.setStatus(StocktakeStatus.DRAFT);
        stocktake.setNote(request.note());
        stocktake.setCreatedBy(creator);
        Stocktake savedStocktake = stocktakeRepository.save(stocktake);

        List<ProductVariant> variants = productVariantRepository.findByIsDeletedFalse();
        Map<Long, BigDecimal> systemQuantityMap = variants.isEmpty() 
                ? Map.of()
                : productVariantRepository.findStockByVariantIdsAndWarehouse(
                        variants.stream().map(ProductVariant::getId).toList(),
                        warehouse.getId())
                            .stream()
                            .collect(Collectors.toMap(
                                    row -> ((Number) row[0]).longValue(),
                                    row -> (BigDecimal) row[1]
                                )
                            );

        List<StocktakeItem> items = variants.stream()
                .map(variant -> {
                    StocktakeItem item = new StocktakeItem();
                    item.setStocktake(savedStocktake);
                    item.setVariant(variant);
                    item.setSystemQuantity(systemQuantityMap.getOrDefault(variant.getId(), BigDecimal.ZERO));
                    item.setDifference(BigDecimal.ZERO);
                    return item;
                })
                .toList();
        List<StocktakeItem> savedItems = stocktakeItemRepository.saveAll(items);

        return new StocktakeDetailResponse(
                toStocktakeResponse(savedStocktake),
                savedItems.stream().map(item -> toItemResponse(item)).toList());
    }

    @Transactional
    public StocktakeDetailResponse updateStocktakeItem(Long stocktakeId, UpdateStocktakeItemsRequest request){
        Stocktake stocktake = stocktakeRepository.findById(stocktakeId)
                    .orElseThrow(() -> new AppException("STOCKTAKE_NOT_FOUND", "Phiếu kiểm kê không tồn tại", HttpStatus.NOT_FOUND));

        if (stocktake.getStatus() != StocktakeStatus.DRAFT && stocktake.getStatus() != StocktakeStatus.REJECTED) {
            throw new AppException("STOCKTAKE_NOT_EDITABLE", "Phiếu không ở trạng thái cho phép nhập số", HttpStatus.CONFLICT);
        }

        List<Long> variantIds = request.items().stream()
                                            .map(item -> item.variantId())
                                            .toList();

        if (new HashSet<>(variantIds).size() != variantIds.size()) {
            throw new AppException("VARIANT_DUPLICATED", "Biến thể bị trùng trong phiếu", HttpStatus.CONFLICT);
        }

        Map<Long, StocktakeItem> existsByVariantId = stocktakeItemRepository.findByStocktake_Id(stocktakeId, null)
                .stream()
                .collect(Collectors.toMap(
                        item -> item.getVariant().getId(),
                        item -> item,
                        (first, second) -> first
                    )
                );

        List<StocktakeItem> toSave = new ArrayList<>();
        for(UpdateStocktakeItemsRequest.Item item : request.items()){
            StocktakeItem stocktakeItem = existsByVariantId.get(item.variantId());
            if (stocktakeItem == null) {
                throw new AppException("VARIANT_NOT_FOUND", "Biến thể không thuộc phiếu kiểm này: " + item.variantId(), HttpStatus.NOT_FOUND);
            }

            if(item.actualQuantity() != null){
                stocktakeItem.setActualQuantity(item.actualQuantity());
                stocktakeItem.setDifference(item.actualQuantity().subtract(stocktakeItem.getSystemQuantity()));
            }

            toSave.add(stocktakeItem);
        }

        stocktakeItemRepository.saveAll(toSave);

        List<StocktakeItem> list = stocktakeItemRepository.findByStocktake_Id(stocktakeId, null);
        return new StocktakeDetailResponse(
            toStocktakeResponse(stocktake),
            list.stream()
                .map(item -> toItemResponse(item))
                .toList()
        );
    }

    @Transactional(readOnly = true)
    public StocktakeDetailResponse getStocktakeDetail(Long id, Long categoryId) {
        Stocktake stocktake = stocktakeRepository.findById(id)
                .orElseThrow(() -> new AppException("STOCKTAKE_NOT_FOUND", "Phiếu kiểm kê không tồn tại", HttpStatus.NOT_FOUND));

        List<StocktakeItem> items = stocktakeItemRepository.findByStocktake_Id(id, categoryId);

        return new StocktakeDetailResponse(
                toStocktakeResponse(stocktake),
                items.stream().map(item -> toItemResponse(item)).toList());
    }

    @Transactional
    public void deleteStocktake(Long stocktakeId){
        Stocktake stocktake = stocktakeRepository.findById(stocktakeId)
                .orElseThrow(() -> new AppException("STOCKTAKE_NOT_FOUND", "Phiếu kiểm kê không tồn tại", HttpStatus.NOT_FOUND));

        if (stocktake.getStatus() != StocktakeStatus.DRAFT) {
            throw new AppException("STOCKTAKE_NOT_DELETABLE", "Chỉ có thể xóa phiếu kiểm kê ở trạng thái nháp", HttpStatus.CONFLICT);
        }

        // stocktake_items có FK ON DELETE CASCADE nên chi tiết phiếu được xóa theo.
        stocktakeRepository.delete(stocktake);
    }

    @Transactional
    public void submitStocktake(Long stocktakeId){
        Stocktake stocktake = stocktakeRepository.findById(stocktakeId)
                .orElseThrow(() -> new AppException("STOCKTAKE_NOT_FOUND", "Phiếu kiểm kê không tồn tại", HttpStatus.NOT_FOUND));

        if (stocktake.getStatus() != StocktakeStatus.DRAFT && stocktake.getStatus() != StocktakeStatus.REJECTED) {
            throw new AppException("STOCKTAKE_NOT_SUBMITTABLE", "Phiếu không ở trạng thái cho phép gửi duyệt", HttpStatus.CONFLICT);
        }

        // phải có 1 item được kiểm kê 0 thì là phiếu bth 0 ý nghĩa
        if (!stocktakeItemRepository.existsByStocktake_IdAndActualQuantityIsNotNull(stocktakeId)) {
            throw new AppException("STOCKTAKE_EMPTY", "Phiếu chưa có sản phẩm nào được kiểm kê", HttpStatus.BAD_REQUEST);
        }

        stocktake.setStatus(StocktakeStatus.PENDING_APPROVAL);
        stocktakeRepository.save(stocktake);
    }

    @Transactional
    public void approveStocktake(Long stocktakeId, Long approverId){
        Stocktake stocktake = stocktakeRepository.findById(stocktakeId)
                .orElseThrow(() -> new AppException("STOCKTAKE_NOT_FOUND", "Phiếu kiểm kê không tồn tại", HttpStatus.NOT_FOUND));

        User approver = userRepository.findById(approverId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));

        if(stocktake.getStatus() != StocktakeStatus.PENDING_APPROVAL){
            throw new AppException("STATUS_NOT_PENDING_APPROVAL", "Trạng thái phiếu chưa hợp lệ", HttpStatus.BAD_REQUEST);
        }

        stocktake.setStatus(StocktakeStatus.APPROVED);
        stocktake.setDecidedBy(approver);
        stocktake.setUpdatedAt(Instant.now());
        stocktakeRepository.save(stocktake);

        List<StocktakeItem> stocktakeItems = stocktakeItemRepository.findByStocktake_IdAndActualQuantityIsNotNull(stocktakeId);
        List<StockMovement> stockMovements = new ArrayList<>();

        for(StocktakeItem stocktakeItem : stocktakeItems){
            if (stocktakeItem.getDifference() == null || stocktakeItem.getDifference().compareTo(BigDecimal.ZERO) == 0) {
                continue;
            }
            StockMovement stockMovement = new StockMovement();
            stockMovement.setVariant(stocktakeItem.getVariant());
            stockMovement.setWarehouse(stocktake.getWarehouse());
            stockMovement.setType(StockMovementType.ADJUSTMENT);
            stockMovement.setQuantity(stocktakeItem.getDifference());
            stockMovement.setReferenceType(StockReferenceType.STOCKTAKE);
            stockMovement.setReferenceId(stocktakeId);
            stockMovement.setCreatedAt(Instant.now());
            stockMovement.setCreatedBy(approver);

            stockMovements.add(stockMovement);
        }

        stockMovementRepository.saveAll(stockMovements);
    }

    @Transactional 
    public void rejectStocktake(Long stocktakeId, RejectStocktakeRequest request, Long rejecterId){
        Stocktake stocktake = stocktakeRepository.findById(stocktakeId)
                .orElseThrow(() -> new AppException("STOCKTAKE_NOT_FOUND", "Phiếu kiểm kê không tồn tại", HttpStatus.NOT_FOUND));

        if(stocktake.getStatus() != StocktakeStatus.PENDING_APPROVAL){
            throw new AppException("STATUS_NOT_PENDING_APPROVAL", "Trạng thái phiếu chưa hợp lệ", HttpStatus.BAD_REQUEST);
        }

        User rejecter = userRepository.findById(rejecterId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));

        stocktake.setStatus(StocktakeStatus.REJECTED);
        stocktake.setRejectReason(request.reason().trim());
        stocktake.setDecidedBy(rejecter);
        stocktake.setUpdatedAt(Instant.now());
        stocktakeRepository.save(stocktake);
    }
    

    private StocktakeResponse toStocktakeResponse(Stocktake stocktake){

        return new StocktakeResponse(
            stocktake.getId(),
            stocktake.getCode(),
            stocktake.getWarehouse().getName(),
            stocktake.getStocktakeDate(),
            stocktake.getStatus(),
            stocktake.getNote(),
            stocktake.getRejectReason(),
            stocktake.getCreatedBy().getFullName(),
            stocktake.getDecidedBy() != null ? stocktake.getDecidedBy().getFullName() : null
        );
    }

    private StocktakeDetailResponse.StocktakeItemResponse toItemResponse(StocktakeItem stocktakeItem){
        ProductVariant variant = stocktakeItem.getVariant();
        Product product = variant.getProduct();
        return new StocktakeDetailResponse.StocktakeItemResponse(
            stocktakeItem.getId(),
            variant.getVariantName(),
            stocktakeItem.getSystemQuantity(),
            stocktakeItem.getActualQuantity(),
            stocktakeItem.getDifference(),
            variant.getId(),
            variant.getSku(),
            product.getUnit(),
            product.getCategory() != null ? product.getCategory().getId() : null,
            product.getCategory() != null ? product.getCategory().getName() : null
        );
    }
}
