package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.StockMovement;

public interface StockMovementRepository extends JpaRepository<StockMovement, Long> {

}
