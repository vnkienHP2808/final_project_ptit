package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.dto.request.CreateTaxCategoryRequest;
import com.smallbizmanager.backend.dto.request.UpdateTaxCategoryRequest;
import com.smallbizmanager.backend.dto.response.TaxCategoryResponse;
import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.InvoiceRepository;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.PurchaseOrderItemRepository;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service 
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Slf4j 
public class TaxCategoryService {

    TaxCategoryRepository taxCategoryRepository;
    TaxCategoryValidator taxCategoryValidator;
    ProductRepository productRepository;
    InvoiceRepository invoiceRepository;
    PurchaseOrderItemRepository purchaseOrderItemRepository;

    @Transactional(readOnly = true)
    public Page<TaxCategoryResponse> getTaxCategories(Pageable pageable){

        Page<TaxCategory> page = taxCategoryRepository.getTaxCategories(pageable);

        return page.map(
            tc -> toTaxCategoryResponse(tc)
        );

    }

    @Transactional
    public TaxCategoryResponse createTaxCategory(CreateTaxCategoryRequest request){
        if (taxCategoryRepository.existsByNameAndEffectiveFrom(request.name().trim(), request.effectiveFrom())) {
            throw new AppException("TAX_NAME_ALREADY_EXISTS","Đã tồn tại phiên bản mức thuế với (tên, ngày bắt đầu hiệu lực) này", HttpStatus.CONFLICT);
        }
        if (request.effectiveTo() != null && request.effectiveFrom().isAfter(request.effectiveTo())) {
            throw new AppException("DATE_CONFLICT", "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc", HttpStatus.BAD_REQUEST);
        }

        TaxCategory taxCategory = new TaxCategory();
        taxCategory.setName(request.name().trim());
        taxCategory.setRate(request.rate());
        taxCategory.setEffectiveFrom(request.effectiveFrom());
        taxCategory.setEffectiveTo(request.effectiveTo());
        taxCategory.setDescription(request.description());
        taxCategory.setCreatedAt(Instant.now());
        taxCategory.setUpdatedAt(Instant.now());

        TaxCategory savedTaxCategory = taxCategoryRepository.save(taxCategory);

        return toTaxCategoryResponse(savedTaxCategory);
    }

    @Transactional
    public TaxCategoryResponse updateTaxCategory(Long id, UpdateTaxCategoryRequest request) {
        TaxCategory taxCategory = taxCategoryValidator.requireExists(id);

        String newName = request.name() != null ? request.name().trim() : taxCategory.getName();
        LocalDate newFrom = request.effectiveFrom() != null ? request.effectiveFrom() : taxCategory.getEffectiveFrom();
        LocalDate newTo = request.effectiveTo() != null ? request.effectiveTo() : taxCategory.getEffectiveTo();
        BigDecimal newRate = request.rate() != null ? request.rate() : taxCategory.getRate();
        String newDescription = request.description() != null ? request.description() : taxCategory.getDescription();

        boolean changedIdentity = !newName.equals(taxCategory.getName()) || !newFrom.isEqual(taxCategory.getEffectiveFrom());
        if (changedIdentity && taxCategoryRepository.existsByNameAndEffectiveFromAndIdNot(newName, newFrom, id)) {
            throw new AppException("TAX_NAME_ALREADY_EXISTS",
                    "Đã tồn tại phiên bản mức thuế với (tên, ngày bắt đầu hiệu lực) này", HttpStatus.CONFLICT);
        }
        if (newTo != null && newFrom.isAfter(newTo)) {
            throw new AppException("DATE_CONFLICT", "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc", HttpStatus.BAD_REQUEST);
        }

        taxCategory.setName(newName);
        taxCategory.setRate(newRate);
        taxCategory.setEffectiveFrom(newFrom);
        taxCategory.setEffectiveTo(newTo);
        taxCategory.setDescription(newDescription);
        taxCategory.setUpdatedAt(Instant.now());

        return toTaxCategoryResponse(taxCategoryRepository.save(taxCategory));
    }

    @Transactional
    public void setTaxForProducts(Long id, List<Long> productIds){
        // chặn gán mức thuế không còn hiệu lực hôm nay
        TaxCategory taxCategory = taxCategoryValidator.requireEffectiveOn(id, LocalDate.now(BusinessClockConfig.ZONE));

        List<Long> distinctIds = productIds.stream().distinct().toList();
        List<Product> products = productRepository.findAllById(distinctIds);

        if(products.size() != distinctIds.size()){
            throw new AppException("PRODUCT_NOT_FOUND", "Có sản phẩm không tồn tại", HttpStatus.NOT_FOUND);
        }
        
        if (products.stream().anyMatch(product -> Boolean.TRUE.equals(product.getIsDeleted()))) {
            throw new AppException("PRODUCT_NOT_FOUND", "Có sản phẩm đã ngừng kinh doanh", HttpStatus.NOT_FOUND);
        }

        for(Product product : products){
            product.setTaxCategory(taxCategory);
        }

        productRepository.saveAll(products);
    }


    // chưa từng dùng ở đâu thì xóa cứng, đã từng dùng thì cho hết hiệu lực
    @Transactional
    public boolean deleteTaxCategory(Long id) {
        TaxCategory taxCategory = taxCategoryRepository.findById(id)
                .orElseThrow(() -> new AppException("TAX_NOT_FOUND", "Không tìm thấy mức thuế", HttpStatus.NOT_FOUND));

        boolean inUse = productRepository.existsByTaxCategory_IdAndIsDeletedFalse(id)
                || invoiceRepository.existsByItemsTaxCategoryId(id)
                || purchaseOrderItemRepository.existsByTaxCategoryId(id);
        if (!inUse) {
            taxCategoryRepository.delete(taxCategory);
            return true;
        }

        // effectiveTo không được trước effectiveFrom
        LocalDate today = LocalDate.now(BusinessClockConfig.ZONE);
        taxCategory.setEffectiveTo(
                taxCategory.getEffectiveFrom() != null && taxCategory.getEffectiveFrom().isAfter(today)
                        ? taxCategory.getEffectiveFrom()
                        : today);
        taxCategoryRepository.save(taxCategory);
        return false;
    }

    private TaxCategoryResponse toTaxCategoryResponse(TaxCategory taxCategory){
        return new TaxCategoryResponse(
                taxCategory.getId(),
                taxCategory.getName(),
                taxCategory.getRate(),
                taxCategory.getEffectiveFrom(),
                taxCategory.getEffectiveTo(),
                taxCategory.getDescription()
            );
    }
}
