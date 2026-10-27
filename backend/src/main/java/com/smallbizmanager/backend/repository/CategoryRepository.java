package com.smallbizmanager.backend.repository;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Category;

public interface CategoryRepository extends JpaRepository<Category, Long> {

    boolean existsByNameIgnoreCase(String name);

    boolean existsByNameIgnoreCaseAndIdNot(String name, Long id);

    @Query(
        value = """
            SELECT c, COUNT(p.id) AS productCount
            FROM Category c
            LEFT JOIN Product p
                ON p.category = c AND p.isDeleted = false
            WHERE c.isDeleted = false
            AND LOWER(c.name) LIKE CONCAT('%', :keyword, '%')
            GROUP BY c
            """,
        countQuery = """
            SELECT COUNT(c)
            FROM Category c
            WHERE c.isDeleted = false
            AND LOWER(c.name) LIKE CONCAT('%', :keyword, '%')
            """
    )
    Page<Object[]> search(@Param("keyword") String keyword, Pageable pageable);


    @Query("SELECT COUNT(p) FROM Product p WHERE p.category.id = :id AND p.isDeleted = false")
    long countActiveProducts(@Param("id") Long id);

}