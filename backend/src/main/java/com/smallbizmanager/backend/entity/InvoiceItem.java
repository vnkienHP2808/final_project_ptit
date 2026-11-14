package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "invoice_items")
@Getter
@Setter
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class InvoiceItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "invoice_id", nullable = false)
    Invoice invoice;

    // Dòng hóa đơn gốc khi đây là dòng của hóa đơn trả hàng; null với dòng bán bình thường
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "original_invoice_item_id")
    InvoiceItem originalInvoiceItem;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "variant_id", nullable = false)
    ProductVariant variant;

    @Column(name = "quantity", precision = 15, scale = 3, nullable = false)
    @NotNull
    @DecimalMin(value = "0", inclusive = false, message = "Số lượng bán phải lớn hơn 0")
    BigDecimal quantity;

    @Column(name = "unit_price", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Giá bán không được âm")
    BigDecimal unitPrice;

    // lưu  giá vốn tại thời điểm bán, phục vụ cho UC trả hàng
    @Column(name = "unit_cost", precision = 15, scale = 2)
    @DecimalMin(value = "0", message = "Giá vốn không được âm")
    BigDecimal unitCost;

    @Column(name = "discount_rate", precision = 5, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Chiết khấu không được âm")
    @DecimalMax(value = "50", message = "Chiết khấu tối đa 50%")
    BigDecimal discountRate = BigDecimal.ZERO;

    @Column(name = "discount_amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    @DecimalMin(value = "0", message = "Tiền chiết khấu không được âm")
    BigDecimal discountAmount = BigDecimal.ZERO;

    @Column(name = "tax_category_id", nullable = false)
    @NotNull(message = "Mức thuế không được để trống")
    Long taxCategoryId;

    @Column(name = "tax_rate", precision = 5, scale = 2, nullable = false)
    @NotNull(message = "Thuế suất không được để trống")
    BigDecimal taxRate = BigDecimal.ZERO;

    @Column(name = "tax_amount", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal taxAmount = BigDecimal.ZERO;

    @Column(name = "line_total", precision = 15, scale = 2, nullable = false)
    @NotNull
    BigDecimal lineTotal;
}
