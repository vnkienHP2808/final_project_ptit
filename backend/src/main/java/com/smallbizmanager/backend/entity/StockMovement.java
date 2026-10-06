package com.smallbizmanager.backend.entity;

import java.math.BigDecimal;
import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;

import com.smallbizmanager.backend.enums.StockMovementType;
import com.smallbizmanager.backend.enums.StockReferenceType;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

// nguyên tắc: CHỈ THÊM, không sửa/xóa
// sai thì ghi thêm dòng ADJUSTMENT
// tồn kho = tổng quantity các dòng cùng cặp (variant, kho)
@Entity
@Table(name = "stock_movements")
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class StockMovement {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    // tồn kho theo dõi biến thể, không phải sản phẩm gốc
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "variant_id", nullable = false)
    ProductVariant variant;

    // xảy ra tại kho nào
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "warehouse_id", nullable = false)
    Warehouse warehouse;

    //nhập (IN), bán (OUT), kiểm kê, trả hàng, chuyển kho...
    @Enumerated(EnumType.STRING)
    @Column(name = "type", length = 30, nullable = false)
    @NotNull(message = "Loại biến động không được để trống")
    StockMovementType type;

    // số lượng thay đổi, khác 0 -> dương = tăng, âm = giảm.
    @Column(name = "quantity", precision = 15, scale = 3, nullable = false)
    @NotNull(message = "Số lượng không được để trống")
    BigDecimal quantity;

    // tham chiếu tới chứng từ gốc (INVOICE, PURCHASE_ORDER, STOCKTAKE, STOCK_TRANSFER)
    @Enumerated(EnumType.STRING)
    @Column(name = "reference_type", length = 30)
    StockReferenceType referenceType;

    @Column(name = "reference_id")
    Long referenceId;

    @Column(name = "note", length = 500)
    String note;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "created_by", nullable = false)
    User createdBy;
}
