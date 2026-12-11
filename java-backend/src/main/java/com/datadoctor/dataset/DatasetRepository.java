package com.datadoctor.dataset;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface DatasetRepository extends JpaRepository<Dataset, Long> {
    List<Dataset> findAllByOwner_EmailOrderByCreatedAtDesc(String email);
}
