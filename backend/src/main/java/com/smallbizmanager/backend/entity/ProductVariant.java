package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;

import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.UpdateTimestamp;
import org.hibernate.type.SqlTypes;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "product_variants")
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class ProductVariant {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    Product product;

    @Column(name = "sku", length = 50, nullable = false, unique = true)
    @NotBlank(message = "SKU không được để trống")
    String sku;

    @Column(name = "barcode", length = 50, unique = true)
    String barcode;

    @Column(name = "variant_name", length = 255, nullable = false)
    @NotBlank(message = "Tên biến thể không được để trống")
    String variantName;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "attributes", columnDefinition = "JSONB")
    Map<String, Object> attributes;

    @Column(name = "cost_price", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Giá nhập không được âm")
    BigDecimal costPrice = BigDecimal.ZERO;

    @Column(name = "sale_price", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Giá bán không được âm")
    BigDecimal salePrice = BigDecimal.ZERO;

    @Column(name = "minimum_stock", precision = 15, scale = 3, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Tồn tối thiểu không được âm")
    BigDecimal minimumStock = BigDecimal.ZERO;

    @Column(name = "is_deleted", nullable = false)
    @NotNull
    Boolean isDeleted = false;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    Instant updatedAt;
}
