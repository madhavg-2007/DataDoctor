package com.datadoctor.dataset;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.Optional;

public interface DatasetExportRepository
        extends JpaRepository<DatasetExport, Long> {

    List<DatasetExport>
    findAllByDataset_IdAndDataset_Owner_EmailOrderByCreatedAtDesc(
            Long datasetId,
            String email
    );

    Optional<DatasetExport>
    findByIdAndDataset_Owner_Email(
            Long id,
            String email
    );
}
