package com.smallbizmanager.backend.service.ai.action;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import tools.jackson.databind.JsonNode;

@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class ProductTaxActionExecutor implements AiActionExecutor {

    ProductRepository productRepository;
    TaxCategoryRepository taxCategoryRepository;

    @Override
    public String kind() {
        return "set_product_tax_category";
    }

    @Override
    @Transactional
    public ActionOutcome change(JsonNode target, JsonNode from, JsonNode to) {
        long productId = target.get("product_id").asLong();
        long fromId = from.get("tax_category_id").asLong();
        long toId = to.get("tax_category_id").asLong();
        Product product = productRepository.findByIdForUpdate(productId).orElse(null);
        if (product == null || Boolean.TRUE.equals(product.getIsDeleted())) {
            return ActionOutcome.failed("Sản phẩm #" + productId + " không còn trong hệ thống");
        }
        TaxCategory current = product.getTaxCategory();
        long currentId = current == null ? -1 : current.getId();
        if (currentId == toId) {
            return ActionOutcome.done();
        }
        if (currentId != fromId) {
            return ActionOutcome.stale("Loại thuế hiện là " + (current == null ? "trống" : current.getName()));
        }
        TaxCategory next = taxCategoryRepository.findById(toId).orElse(null);
        if (next == null) {
            return ActionOutcome.failed("Loại thuế #" + toId + " không còn trong hệ thống");
        }
        product.setTaxCategory(next);
        productRepository.save(product);
        return ActionOutcome.done();
    }
}
