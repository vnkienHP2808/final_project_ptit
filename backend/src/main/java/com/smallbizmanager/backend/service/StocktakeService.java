package com.smallbizmanager.backend.service;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.CreateStocktakeRequest;
import com.smallbizmanager.backend.dto.response.StocktakeDetailResponse;
import com.smallbizmanager.backend.dto.response.StocktakeResponse;
import com.smallbizmanager.backend.entity.Stocktake;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.Warehouse;
import com.smallbizmanager.backend.enums.StocktakeStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.StocktakeRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.WarehouseRepository;
import com.smallbizmanager.backend.util.CodeGenerator;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service 
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Slf4j
public class StocktakeService {

    StocktakeRepository stocktakeRepository;
    WarehouseRepository warehouseRepository;
    UserRepository userRepository;
    CodeGenerator codeGenerator;

    @Transactional(readOnly = true)
    public Page<StocktakeResponse> getStocktakes(Long warehouseId, LocalDate date, Pageable pageable){

        Page<Stocktake> page = stocktakeRepository.getListStocktakes(warehouseId, date, pageable);

        return page.map(stocktake -> toStocktakeResponse(stocktake));
        
    }

    @Transactional
    public StocktakeDetailResponse createStocktake(CreateStocktakeRequest request, Long createdById){
        if (request.stocktakeDate().isAfter(LocalDate.now())) {
            throw new AppException("DATE_NOT_ACCEPTABLE", "Ngày kiểm kê không được là ngày tương lai", HttpStatus.BAD_REQUEST);
        }

        Warehouse warehouse = warehouseRepository.findById(request.warehouseId())
                .orElseThrow(() -> new AppException("WAREHOUSE_NOT_FOUND", "Kho không tồn tại", HttpStatus.NOT_FOUND));
        User creator = userRepository.findById(createdById)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));

        String datePart = request.stocktakeDate().format(DateTimeFormatter.BASIC_ISO_DATE);
        String code = codeGenerator.nextCode(
                "st:seq:" + datePart,
                seq -> "KK_" + datePart + "_" + String.format("%03d", seq),
                () -> stocktakeRepository.findMaxSequenceForDatePrefix("KK_" + datePart + "_%"),
                stocktakeRepository::existsByCode);

        Stocktake stocktake = new Stocktake();
        stocktake.setCode(code);
        stocktake.setWarehouse(warehouse);
        stocktake.setStocktakeDate(request.stocktakeDate());
        stocktake.setStatus(StocktakeStatus.DRAFT);
        stocktake.setNote(request.note());
        stocktake.setCreatedBy(creator);
        Stocktake savedStocktake = stocktakeRepository.save(stocktake);

        return new StocktakeDetailResponse(
                toStocktakeResponse(savedStocktake),
                List.of());
    }

    private StocktakeResponse toStocktakeResponse(Stocktake stocktake){

        return new StocktakeResponse(
            stocktake.getId(),
            stocktake.getCode(),
            stocktake.getWarehouse().getName(),
            stocktake.getStocktakeDate(),
            stocktake.getStatus(),
            stocktake.getNote(),
            stocktake.getCreatedBy().getFullName(),
            stocktake.getApprovedBy() != null ? stocktake.getApprovedBy().getFullName() : null
        );
    }
}
