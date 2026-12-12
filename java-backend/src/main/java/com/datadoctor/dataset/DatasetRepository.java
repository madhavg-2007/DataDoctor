
package com.datadoctor.dataset;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.Optional;

public interface DatasetRepository extends JpaRepository<Dataset, Long> {

    List<Dataset> findAllByOwner_EmailOrderByCreatedAtDesc(String email);

    Optional<Dataset> findByIdAndOwner_Email(Long id, String email);
}
