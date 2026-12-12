package com.datadoctor.dataset;

import jakarta.persistence.*;
import java.time.LocalDateTime;

@Entity
@Table(
    name = "dataset_exports",
    indexes = @Index(
        name = "idx_dataset_exports_dataset_created",
        columnList = "dataset_id, created_at"
    )
)
public class DatasetExport {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "dataset_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_dataset_exports_dataset")
    )
    private Dataset dataset;

    @Column(nullable = false, length = 10)
    private String format;

    @Column(nullable = false, length = 255)
    private String filename;

    @Column(nullable = false, length = 500)
    private String storagePath;

    @Column(nullable = false)
    private Long fileSizeBytes;

    @Lob
    @Column(columnDefinition = "LONGTEXT")
    private String cleaningOptionsJson;

    @Column(nullable = false)
    private LocalDateTime createdAt;

    protected DatasetExport() {
    }

    public DatasetExport(
            Dataset dataset,
            String format,
            String filename,
            String storagePath,
            Long fileSizeBytes,
            String cleaningOptionsJson) {

        this.dataset = dataset;
        this.format = format;
        this.filename = filename;
        this.storagePath = storagePath;
        this.fileSizeBytes = fileSizeBytes;
        this.cleaningOptionsJson = cleaningOptionsJson;
        this.createdAt = LocalDateTime.now();
    }

    public Long getId() {
        return id;
    }

    public Dataset getDataset() {
        return dataset;
    }

    public String getFormat() {
        return format;
    }

    public String getFilename() {
        return filename;
    }

    public String getStoragePath() {
        return storagePath;
    }

    public Long getFileSizeBytes() {
        return fileSizeBytes;
    }

    public String getCleaningOptionsJson() {
        return cleaningOptionsJson;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }
}
