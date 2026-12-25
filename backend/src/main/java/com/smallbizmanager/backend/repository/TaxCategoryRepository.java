package com.smallbizmanager.backend.repository;

import java.time.LocalDate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

import com.smallbizmanager.backend.entity.TaxCategory;

public interface TaxCategoryRepository extends JpaRepository<TaxCategory, Long> {

    boolean existsByNameAndEffectiveFrom(String name, LocalDate effectiveFrom);

    boolean existsByNameAndEffectiveFromAndIdNot(String name, LocalDate effectiveFrom, Long id);

    @Query(value = """
            SELECT tc FROM TaxCategory tc
            """,
        countQuery = """
                SELECT COUNT(tc) FROM TaxCategory tc
                """)
    Page<TaxCategory> getTaxCategories(Pageable pageable);
}
