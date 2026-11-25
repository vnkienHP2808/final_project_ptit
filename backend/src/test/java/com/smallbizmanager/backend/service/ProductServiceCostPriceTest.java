package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.request.UpdateProductRequest;
import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttachmentRepository;
import com.smallbizmanager.backend.repository.CategoryRepository;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;

// Giá vốn bình quân gia quyền chỉ đổi qua nhập hàng / hàng trả lại, không gõ tay khi còn tồn kho.
@ExtendWith(MockitoExtension.class)
class ProductServiceCostPriceTest {

    @Mock ProductRepository productRepository;
    @Mock ProductVariantRepository productVariantRepository;
    @Mock CategoryRepository categoryRepository;
    @Mock TaxCategoryValidator taxCategoryValidator;
    @Mock AttachmentRepository attachmentRepository;
    @Mock AttachmentService attachmentService;

    @InjectMocks ProductService service;

    ProductVariant variant;

    @BeforeEach
    void setUp() {
        Product product = new Product();
        product.setId(1L);
        product.setName("Nước suối");
        product.setUnit("chai");
        product.setIsDeleted(false);
        variant = new ProductVariant();
        variant.setId(10L);
        variant.setProduct(product);
        variant.setSku("NS-500");
        variant.setVariantName("Chai 500ml");
        variant.setCostPrice(new BigDecimal("4000.00"));
        when(productRepository.findById(1L)).thenReturn(Optional.of(product));
        when(productVariantRepository.findByProduct_IdAndIsDeletedFalse(1L)).thenReturn(List.of(variant));
    }

    private static UpdateProductRequest withCost(String cost) {
        UpdateProductRequest.VariantUpdate line = new UpdateProductRequest.VariantUpdate(
                10L, null, null, null, null, new BigDecimal(cost), null, null);
        return new UpdateProductRequest(null, null, null, null, null, List.of(line), null, null, null);
    }

    private void stockIs(String quantity) {
        List<Object[]> rows = List.<Object[]>of(new Object[] {10L, new BigDecimal(quantity)});
        when(productVariantRepository.findStockByVariantIds(List.of(10L))).thenReturn(rows);
    }

    @Test
    void refusesANewCostWhileTheVariantHasStock() {
        stockIs("120");

        AppException error = assertThrows(AppException.class,
                () -> service.updateProduct(1L, withCost("5000"), List.of(), 1L));

        assertEquals("COST_PRICE_LOCKED", error.getCode());
        assertTrue(error.getMessage().contains("NS-500"));
        assertEquals(0, new BigDecimal("4000").compareTo(variant.getCostPrice()));
    }

    @Test
    void acceptsTheUnchangedCostTheFormSendsBack() {
        lenient().when(productVariantRepository.findBySkuIn(anyList())).thenReturn(List.of());

        try {
            service.updateProduct(1L, withCost("4000"), List.of(), 1L);
        } catch (AppException ignored) {
            // phần dựng kết quả sau khi lưu không thuộc phạm vi test này
        }

        verify(productVariantRepository, never()).findStockByVariantIds(anyList());
        assertEquals(0, new BigDecimal("4000").compareTo(variant.getCostPrice()));
    }

    @Test
    void allowsSettingTheCostOfAVariantWithNoStock() {
        stockIs("0");

        try {
            service.updateProduct(1L, withCost("5000"), List.of(), 1L);
        } catch (AppException ignored) {
            // phần dựng kết quả sau khi lưu không thuộc phạm vi test này
        }

        assertEquals(0, new BigDecimal("5000").compareTo(variant.getCostPrice()));
    }
}
