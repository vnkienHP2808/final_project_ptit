package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.CostAllocationRequest;
import com.smallbizmanager.backend.dto.response.CostAllocationResponse;
import com.smallbizmanager.backend.entity.CostAllocation;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CostAllocationRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Tỉ lệ phân bổ chi phí lương theo phòng ban: tổng mỗi phòng không vượt 100%
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class CostAllocationService {

    CostAllocationRepository costAllocationRepository;

    @Transactional
    public CostAllocationResponse create(CostAllocationRequest request) {
        String department = request.department().trim();
        String costObject = request.costObject().trim().toUpperCase();
        boolean duplicate = costAllocationRepository.findByDepartmentOrderByCostObjectAsc(department)
                .stream().anyMatch(a -> a.getCostObject().equalsIgnoreCase(costObject));
        if (duplicate) {
            throw new AppException("ALLOCATION_DUPLICATE",
                    "Phòng %s đã phân bổ cho đối tượng %s".formatted(department, costObject),
                    HttpStatus.CONFLICT);
        }
        requireTotalWithin100(department, costObject, request.percent(), null);
        CostAllocation allocation = new CostAllocation();
        allocation.setDepartment(department);
        allocation.setCostObject(costObject);
        allocation.setPercent(request.percent());
        allocation.setNote(request.note());
        return toResponse(costAllocationRepository.save(allocation));
    }

    @Transactional
    public CostAllocationResponse update(Long id, CostAllocationRequest request) {
        CostAllocation allocation = costAllocationRepository.findById(id)
                .orElseThrow(() -> new AppException("ALLOCATION_NOT_FOUND",
                        "Không tìm thấy dòng phân bổ", HttpStatus.NOT_FOUND));
        String department = request.department().trim();
        String costObject = request.costObject().trim().toUpperCase();
        boolean duplicate = costAllocationRepository.findByDepartmentOrderByCostObjectAsc(department)
                .stream()
                .filter(a -> !id.equals(a.getId()))
                .anyMatch(a -> a.getCostObject().equalsIgnoreCase(costObject));
        if (duplicate) {
            throw new AppException("ALLOCATION_DUPLICATE",
                    "Phòng %s đã phân bổ cho đối tượng %s".formatted(department, costObject),
                    HttpStatus.CONFLICT);
        }
        requireTotalWithin100(department, costObject, request.percent(), id);
        allocation.setDepartment(department);
        allocation.setCostObject(costObject);
        allocation.setPercent(request.percent());
        allocation.setNote(request.note());
        return toResponse(costAllocationRepository.save(allocation));
    }

    @Transactional(readOnly = true)
    public List<CostAllocationResponse> listAll() {
        return costAllocationRepository.findAllByOrderByDepartmentAscCostObjectAsc()
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        if (!costAllocationRepository.existsById(id)) {
            throw new AppException("ALLOCATION_NOT_FOUND",
                    "Không tìm thấy dòng phân bổ", HttpStatus.NOT_FOUND);
        }
        costAllocationRepository.deleteById(id);
    }

    // Tổng tỉ lệ của phòng (trừ dòng đang sửa) cộng thêm mới không vượt 100%
    private void requireTotalWithin100(
            String department, String costObject, BigDecimal percent, Long editingId) {
        BigDecimal total = costAllocationRepository.findByDepartmentOrderByCostObjectAsc(department)
                .stream()
                .filter(a -> editingId == null || !editingId.equals(a.getId()))
                .filter(a -> !a.getCostObject().equalsIgnoreCase(costObject))
                .map(CostAllocation::getPercent)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        if (total.add(percent).compareTo(BigDecimal.valueOf(100)) > 0) {
            throw new AppException("ALLOCATION_OVER_100",
                    "Tổng tỉ lệ phân bổ của phòng %s vượt 100%% (đang %s%%)".formatted(
                            department, total.stripTrailingZeros().toPlainString()),
                    HttpStatus.BAD_REQUEST);
        }
    }

    private CostAllocationResponse toResponse(CostAllocation allocation) {
        return new CostAllocationResponse(
                allocation.getId(),
                allocation.getDepartment(),
                allocation.getCostObject(),
                allocation.getPercent(),
                allocation.getNote());
    }
}
