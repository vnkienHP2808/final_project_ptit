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
import com.smallbizmanager.backend.entity.Warehouse;
import com.smallbizmanager.backend.repository.PurchaseOrderItemRepository;
import com.smallbizmanager.backend.repository.PurchaseOrderRepository;

@ExtendWith(MockitoExtension.class)
class PurchaseOrderServiceTest {
    @Mock PurchaseOrderRepository orders;
    @Mock PurchaseOrderItemRepository items;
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
}
