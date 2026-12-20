package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.dto.request.CreateProductRequest;
import com.smallbizmanager.backend.dto.request.UpdateProductRequest;
import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttachmentRepository;
import com.smallbizmanager.backend.repository.CategoryRepository;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;

// Mức thuế còn hiệu lực xét theo ngày Việt Nam, không theo giờ máy chủ (container chạy UTC): 00:30 ngày 01/01/2027
// giờ VN vẫn là 31/12/2026 theo UTC. Nhập sản phẩm từ file cũng xét theo ngày VN nên hai bên phải khớp.
@ExtendWith(MockitoExtension.class)
class ProductServiceBusinessDateTest {

    static final LocalDate VN_TODAY = LocalDate.of(2027, 1, 1);

    @Mock ProductRepository productRepository;
    @Mock ProductVariantRepository productVariantRepository;
    @Mock CategoryRepository categoryRepository;
    @Mock TaxCategoryValidator taxCategoryValidator;
    @Mock AttachmentRepository attachmentRepository;
    @Mock AttachmentService attachmentService;

    ProductService service;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(Instant.parse("2026-12-31T17:30:00Z"), BusinessClockConfig.ZONE);
        service = new ProductService(productRepository, productVariantRepository, categoryRepository,
                taxCategoryValidator, attachmentRepository, attachmentService, clock);
        // dừng ngay ở bước kiểm thuế, chỉ cần biết ngày được dùng
        when(taxCategoryValidator.requireEffectiveOn(eq(3L), any()))
                .thenThrow(new AppException("STOP", "dừng ở bước kiểm thuế", HttpStatus.BAD_REQUEST));
    }

    @Test
    void createProduct_kiemThueTheoNgayVietNam() {
        CreateProductRequest request = new CreateProductRequest(
                new CreateProductRequest.CreateProduct("Nước suối", null, null, "chai", 3L),
                List.of(new CreateProductRequest.CreateProductVariant("NS-500", null, "500ml", null,
                        new BigDecimal("4000"), new BigDecimal("6000"), BigDecimal.ZERO)));

        AppException e = assertThrows(AppException.class, () -> service.createProduct(request, List.of(), 1L));

        assertEquals("STOP", e.getCode());
        verify(taxCategoryValidator).requireEffectiveOn(3L, VN_TODAY);
    }

    @Test
    void updateProduct_kiemThueTheoNgayVietNam() {
        Product product = new Product();
        product.setId(1L);
        product.setIsDeleted(false);
        when(productRepository.findById(1L)).thenReturn(Optional.of(product));
        UpdateProductRequest request = new UpdateProductRequest(null, null, null, null, 3L, null, null, null, null);

        AppException e = assertThrows(AppException.class,
                () -> service.updateProduct(1L, request, List.of(), 1L));

        assertEquals("STOP", e.getCode());
        verify(taxCategoryValidator).requireEffectiveOn(3L, VN_TODAY);
    }
}
