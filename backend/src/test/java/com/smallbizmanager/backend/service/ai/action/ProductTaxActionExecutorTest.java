package com.smallbizmanager.backend.service.ai.action;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

// Đổi loại thuế sản phẩm: ghi khi hiện tại = from, coi như đã ghi khi hiện tại = to, còn lại là dữ liệu đã đổi
class ProductTaxActionExecutorTest {

    final ObjectMapper mapper = JsonMapper.builder().build();
    final ProductRepository products = mock(ProductRepository.class);
    final TaxCategoryRepository categories = mock(TaxCategoryRepository.class);
    final ProductTaxActionExecutor executor = new ProductTaxActionExecutor(products, categories);

    JsonNode json(String text) {
        return mapper.readTree(text);
    }

    static TaxCategory category(long id, String code) {
        TaxCategory category = new TaxCategory();
        category.setId(id);
        category.setName(code);
        return category;
    }

    Product product(long categoryId) {
        Product product = new Product();
        product.setId(12L);
        product.setIsDeleted(false);
        product.setTaxCategory(category(categoryId, "VAT" + categoryId));
        when(products.findByIdForUpdate(12L)).thenReturn(Optional.of(product));
        return product;
    }

    ActionOutcome run() {
        return executor.change(json("{\"product_id\":12}"), json("{\"tax_category_id\":3}"),
                json("{\"tax_category_id\":4}"));
    }

    @Test
    void writesWhenTheProductStillHasTheOldCategory() {
        Product product = product(3);
        when(categories.findById(4L)).thenReturn(Optional.of(category(4, "VAT10")));
        assertThat(run().result()).isEqualTo(ActionOutcome.Result.DONE);
        assertThat(product.getTaxCategory().getId()).isEqualTo(4L);
        verify(products).save(product);
    }

    @Test
    void alreadyTheNewCategoryIsDoneWithoutWriting() {
        product(4);
        assertThat(run().result()).isEqualTo(ActionOutcome.Result.DONE);
        verify(products, never()).save(any());
    }

    @Test
    void aCategoryChangedSinceTheProposalIsStale() {
        product(5);
        ActionOutcome outcome = run();
        assertThat(outcome.result()).isEqualTo(ActionOutcome.Result.STALE);
        assertThat(outcome.detail()).contains("VAT5");
        verify(products, never()).save(any());
    }

    @Test
    void aDeletedProductOrAMissingCategoryFails() {
        when(products.findByIdForUpdate(12L)).thenReturn(Optional.empty());
        assertThat(run().result()).isEqualTo(ActionOutcome.Result.FAILED);
        product(3);
        when(categories.findById(4L)).thenReturn(Optional.empty());
        assertThat(run().detail()).contains("#4");
    }
}
