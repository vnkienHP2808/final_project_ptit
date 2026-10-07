package com.smallbizmanager.backend.repository;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.TaxCategory;

public interface TaxCategoryRepository extends JpaRepository<TaxCategory, Long> {

    boolean existsByName(String name);

    Page<TaxCategory> getTaxCategories(Pageable pageable);
}
