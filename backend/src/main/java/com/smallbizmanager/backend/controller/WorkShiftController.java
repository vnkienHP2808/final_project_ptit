package com.smallbizmanager.backend.controller;

import java.util.List;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.WorkShiftRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.WorkShiftResponse;
import com.smallbizmanager.backend.service.WorkShiftService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/work-shifts")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class WorkShiftController {

    WorkShiftService workShiftService;

    @GetMapping("")
    public ApiResponse<List<WorkShiftResponse>> list() {
        return ApiResponse.<List<WorkShiftResponse>>builder()
                .code(200)
                .message("Lấy danh sách ca làm việc thành công")
                .data(workShiftService.list())
                .build();
    }

    @PostMapping("")
    public ApiResponse<WorkShiftResponse> create(@Valid @RequestBody WorkShiftRequest request) {
        return ApiResponse.<WorkShiftResponse>builder()
                .code(201)
                .message("Tạo ca làm việc thành công")
                .data(workShiftService.create(request))
                .build();
    }

    @PutMapping("/{id}")
    public ApiResponse<WorkShiftResponse> update(
            @PathVariable(name = "id") Long id,
            @Valid @RequestBody WorkShiftRequest request) {
        return ApiResponse.<WorkShiftResponse>builder()
                .code(200)
                .message("Cập nhật ca làm việc thành công")
                .data(workShiftService.update(id, request))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable(name = "id") Long id) {
        workShiftService.delete(id);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Xóa ca làm việc thành công")
                .data(null)
                .build();
    }
}
