package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.Category;

public interface CategoryRepository extends JpaRepository<Category, Long> {

    boolean existsByTaxCategory_Id(Long taxCategoryId);

}
