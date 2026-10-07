package com.smallbizmanager.backend.service;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.CreateTaxCategoryRequest;
import com.smallbizmanager.backend.dto.response.TaxCategoryResponse;
import com.smallbizmanager.backend.entity.Category;
import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CategoryRepository;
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
    CategoryRepository categoryRepository;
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
        if (taxCategoryRepository.existsByName(request.name().trim())) {
            throw new AppException("TAX_NAME_ALREADY_EXISTS", "Tên mức thuế đã tồn tại", HttpStatus.CONFLICT);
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
    public void setTaxForCategories(Long id, List<Long> categoryIds){
        TaxCategory taxCategory = taxCategoryRepository.findById(id)
                .orElseThrow(() -> new AppException("TAX_NOT_FOUND", "Không tìm thấy loại thuế", HttpStatus.NOT_FOUND));

        List<Category> categories = categoryRepository.findAllById(categoryIds);

        if(categories.size() != categoryIds.size()){
            throw new AppException("CATEGORY_NOT_FOUND", "Có loại sản phẩm không tồn tại", HttpStatus.NOT_FOUND);
        }

        for(Category category : categories){
            category.setTaxCategory(taxCategory);
        }

        categoryRepository.saveAll(categories);
    }

    @Transactional
    public void setTaxForProducts(Long id, List<Long> productIds){
        TaxCategory taxCategory = taxCategoryRepository.findById(id)
                .orElseThrow(() -> new AppException("TAX_NOT_FOUND", "Không tìm thấy loại thuế", HttpStatus.NOT_FOUND));

        List<Product> products = productRepository.findAllById(productIds);

        if(products.size() != productIds.size()){
            throw new AppException("PRODUCT_NOT_FOUND", "Có sản phẩm không tồn tại", HttpStatus.NOT_FOUND);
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

        boolean inUse = productRepository.existsByTaxCategory_Id(id)
                || categoryRepository.existsByTaxCategory_Id(id)
                || invoiceRepository.existsByItemsTaxCategoryId(id)
                || purchaseOrderItemRepository.existsByTaxCategoryId(id);
        if (!inUse) {
            taxCategoryRepository.delete(taxCategory);
            return true;
        }

        taxCategory.setEffectiveTo(LocalDate.now());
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
