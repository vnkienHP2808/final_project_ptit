package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.entity.PurchaseOrder;
import com.smallbizmanager.backend.entity.PurchaseOrderItem;
import com.smallbizmanager.backend.entity.Supplier;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.Warehouse;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.PurchaseOrderItemRepository;
import com.smallbizmanager.backend.repository.PurchaseOrderRepository;
import com.smallbizmanager.backend.repository.StockMovementRepository;
import com.smallbizmanager.backend.repository.UserRepository;

@ExtendWith(MockitoExtension.class)
class PurchaseOrderServiceTest {
    @Mock PurchaseOrderRepository orders;
    @Mock PurchaseOrderItemRepository items;
    @Mock StockMovementRepository movements;
    @Mock ProductVariantRepository variants;
    @Mock UserRepository users;
    @InjectMocks PurchaseOrderService service;

    @Test
    void detailIncludesProductAndVariantNamesForEditingDraftLines() {
        Product product = new Product();
        product.setName("Áo thun");
        product.setUnit("cái");
        ProductVariant variant = new ProductVariant();
        variant.setId(101L);
        variant.setSku("AO-M");
        variant.setVariantName("Áo thun M");
        variant.setProduct(product);
        Supplier supplier = new Supplier();
        supplier.setName("May Việt");
        Warehouse warehouse = new Warehouse();
        warehouse.setName("Kho chính");
        PurchaseOrder order = new PurchaseOrder();
        order.setId(9L);
        order.setSupplier(supplier);
        order.setWarehouse(warehouse);
        PurchaseOrderItem item = new PurchaseOrderItem();
        item.setVariant(variant);
        item.setQuantity(new BigDecimal("4"));
        item.setLineTotal(new BigDecimal("220000"));
        when(orders.findWithDetailsById(9L)).thenReturn(Optional.of(order));
        when(items.findByPurchaseOrder_Id(9L)).thenReturn(List.of(item));

        var result = service.getDetailPurchaseOrder(9L).items().getFirst();
        assertEquals("Áo thun", result.productName());
        assertEquals("Áo thun M", result.variantName());
        assertEquals("AO-M", result.sku());
        assertEquals(new BigDecimal("4"), result.quantity());
        assertEquals(new BigDecimal("220000"), result.lineTotal());
    }

    @Test
    void completingPurchaseOrderAveragesAgainstStockInAllWarehouses() {
        ProductVariant variant = prepareOrder(List.of(new InboundLine("10", "200000")));

        // Tồn 10 nằm ở kho khác, kho nhận đang trống: vẫn phải tính trên tổng 10.
        when(variants.findStockByVariantIds(List.of(101L)))
                .thenReturn(List.<Object[]>of(new Object[] { 101L, new BigDecimal("10") }));

        service.completePurchaseOrder(9L, 1L);

        assertEquals(new BigDecimal("150000.00"), variant.getCostPrice());
    }

    @Test
    void duplicateVariantLinesAreAggregatedBeforeAveraging() {
        ProductVariant variant = prepareOrder(List.of(
                new InboundLine("5", "100000"),
                new InboundLine("5", "300000")));

        when(variants.findStockByVariantIds(List.of(101L)))
                .thenReturn(List.<Object[]>of(new Object[] { 101L, new BigDecimal("10") }));

        service.completePurchaseOrder(9L, 1L);

        // (10 × 100.000 + 5 × 100.000 + 5 × 300.000) / 20 = 150.000
        assertEquals(new BigDecimal("150000.00"), variant.getCostPrice());
    }

    private ProductVariant prepareOrder(List<InboundLine> lines) {
        Product product = new Product();
        product.setName("Áo thun");
        product.setUnit("cái");
        ProductVariant variant = new ProductVariant();
        variant.setId(101L);
        variant.setSku("AO-M");
        variant.setVariantName("Áo thun M");
        variant.setProduct(product);
        variant.setCostPrice(new BigDecimal("100000"));

        Supplier supplier = new Supplier();
        supplier.setName("May Việt");
        Warehouse warehouse = new Warehouse();
        warehouse.setName("Kho nhận");

        PurchaseOrder order = new PurchaseOrder();
        order.setId(9L);
        order.setStatus(PurchaseOrderStatus.DRAFT);
        order.setSupplier(supplier);
        order.setWarehouse(warehouse);

        List<PurchaseOrderItem> orderItems = lines.stream().map(line -> {
            PurchaseOrderItem item = new PurchaseOrderItem();
            item.setPurchaseOrder(order);
            item.setVariant(variant);
            item.setQuantity(line.quantity());
            item.setUnitCost(line.unitCost());
            return item;
        }).toList();

        when(orders.findByIdForUpdate(9L)).thenReturn(Optional.of(order));
        when(users.findById(1L)).thenReturn(Optional.of(new User()));
        when(items.findByPurchaseOrder_Id(9L)).thenReturn(orderItems);
        when(variants.findByIdInForUpdate(List.of(101L))).thenReturn(List.of(variant));
        when(orders.save(order)).thenReturn(order);

        return variant;
    }

    private record InboundLine(BigDecimal quantity, BigDecimal unitCost) {
        private InboundLine(String quantity, String unitCost) {
            this(new BigDecimal(quantity), new BigDecimal(unitCost));
        }
    }
}
