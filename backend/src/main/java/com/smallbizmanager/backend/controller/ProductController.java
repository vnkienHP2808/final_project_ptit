package com.smallbizmanager.backend.controller;

import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.CreateProductRequest;
import com.smallbizmanager.backend.dto.request.ProductImportConfirmRequest;
import com.smallbizmanager.backend.dto.request.UpdateProductRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.ProductDetailResponse;
import com.smallbizmanager.backend.dto.response.ProductImportOptionsResponse;
import com.smallbizmanager.backend.dto.response.ProductImportPreviewResponse;
import com.smallbizmanager.backend.dto.response.ProductImportResultResponse;
import com.smallbizmanager.backend.dto.response.ProductSumary;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ProductService;
import com.smallbizmanager.backend.service.productimport.ProductImportService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/products")
@PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class ProductController {

    ProductService productService;
    ProductImportService productImportService;

    // Kế toán cần xem sản phẩm để gán mức thuế; nhân viên kho quản lý sản phẩm.
    @GetMapping("")
    @PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF', 'ACCOUNTANT')")
    public ApiResponse<Page<ProductSumary>> getProducts(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size,
        @RequestParam(name = "search", required = false) String search,
        @RequestParam(name = "categoryId", required = false) Long categoryId
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "id"));

        Page<ProductSumary> data = productService.getProducts(search, categoryId, pageable);
        return ApiResponse.<Page<ProductSumary>>builder()
                        .code(200)
                        .message("Lấy danh sách sản phẩm thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF', 'ACCOUNTANT')")
    public ApiResponse<ProductDetailResponse> getProductDetail(@PathVariable(name = "id") Long id){

        ProductDetailResponse data = productService.getProductDetail(id);
        return ApiResponse.<ProductDetailResponse>builder()
                        .code(200)
                        .message("Lấy chi tiết sản phẩm thành công")
                        .data(data)
                        .build();
    }

    @PostMapping(value = "", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ApiResponse<ProductDetailResponse> createProduct(
        @RequestPart(name = "data") @Valid CreateProductRequest request,
        @RequestPart(name = "images", required = false) List<MultipartFile> images,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        ProductDetailResponse data = productService.createProduct(request, images, me.getUserId());
        return ApiResponse.<ProductDetailResponse>builder()
                        .code(201)
                        .message("Tạo mới sản phẩm thành công")
                        .data(data)
                        .build();
    }

    // file Excel mẫu để nhập sản phẩm (spec 2026-11-27-product-import §5.6)
    @GetMapping("/import-template")
    public ResponseEntity<byte[]> downloadImportTemplate() {
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment()
                        .filename("mau-nhap-san-pham.xlsx").build().toString())
                .contentType(MediaType.parseMediaType(
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
                .body(productImportService.buildTemplate());
    }

    // hộp thoại nhập hỏi trước khi chọn file: có đọc .md, .docx, PDF, ảnh bằng AI không
    @GetMapping("/import-options")
    public ApiResponse<ProductImportOptionsResponse> importOptions() {
        return ApiResponse.<ProductImportOptionsResponse>builder()
                .code(200)
                .message("Thông tin nhập sản phẩm từ file")
                .data(productImportService.importOptions())
                .build();
    }

    // đọc file và trả bản xem trước, chưa ghi DB
    @PostMapping(value = "/import-preview", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ApiResponse<ProductImportPreviewResponse> previewImport(
        @RequestParam(name = "file") MultipartFile file,
        // Đợt 2: cột người dùng chọn ở bảng ghép cột (chuỗi JSON), chỉ có khi xem trước lại
        @RequestParam(name = "columns", required = false) String columns,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        return ApiResponse.<ProductImportPreviewResponse>builder()
                .code(200)
                .message("Đọc file sản phẩm thành công")
                .data(productImportService.preview(file, columns, me))
                .build();
    }

    // kiểm tra lại và tạo các sản phẩm hợp lệ; sản phẩm lỗi trả về để người dùng sửa
    @PostMapping("/import-confirm")
    public ApiResponse<ProductImportResultResponse> confirmImport(
        @Valid @RequestBody ProductImportConfirmRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        ProductImportResultResponse data = productImportService.confirm(request, me.getUserId());
        return ApiResponse.<ProductImportResultResponse>builder()
                .code(200)
                .message("Đã tạo %d sản phẩm, bỏ qua %d sản phẩm".formatted(data.createdCount(), data.skippedCount()))
                .data(data)
                .build();
    }

    // Đợt 3: kiểm lại bản xem trước người dùng đã sửa (file AI đọc), chưa ghi DB
    @PostMapping("/import-check")
    public ApiResponse<ProductImportPreviewResponse> checkImport(@Valid @RequestBody ProductImportConfirmRequest request) {
        return ApiResponse.<ProductImportPreviewResponse>builder()
                .code(200)
                .message("Đã kiểm tra lại")
                .data(productImportService.check(request))
                .build();
    }

    @PutMapping(value = "/{id}", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ApiResponse<ProductDetailResponse> updateProduct(
        @PathVariable(name = "id") Long productId,
        @RequestPart(name = "data") @Valid UpdateProductRequest request,
        @RequestPart(name = "images", required = false) List<MultipartFile> images,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        ProductDetailResponse data = productService.updateProduct(productId, request, images, me.getUserId());
        return ApiResponse.<ProductDetailResponse>builder()
                        .code(200)
                        .message("Cập nhật thông tin sản phẩm thành công")
                        .data(data)
                        .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> deleteProduct(@PathVariable(name = "id") Long productId) {

        productService.deleteProduct(productId);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Xóa sản phẩm thành công")
                        .data(null)
                        .build();
    }
}
