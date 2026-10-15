package com.smallbizmanager.backend.controller;

import java.util.List;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.BonusRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.BonusResponse;
import com.smallbizmanager.backend.service.BonusService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Thưởng kỳ: tháng 13, Tết, lễ, hiệu quả (cộng vào thu nhập chịu thuế cùng kỳ)
@RestController
@RequestMapping("/api/bonuses")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class BonusController {

    BonusService bonusService;

    @PostMapping("")
    public ApiResponse<BonusResponse> create(@Valid @RequestBody BonusRequest request) {
        return ApiResponse.<BonusResponse>builder()
                .code(200)
                .message("Lưu thưởng thành công")
                .data(bonusService.create(request))
                .build();
    }

    @GetMapping("")
    public ApiResponse<List<BonusResponse>> listByPeriod(
            @RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<List<BonusResponse>>builder()
                .code(200)
                .message("Lấy thưởng thành công")
                .data(bonusService.listByPeriod(month))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        bonusService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa thưởng thành công")
                .build();
    }
}
