package com.datadoctor.dataset;

import com.datadoctor.user.User;
import jakarta.persistence.*;
import java.time.LocalDateTime;

@Entity
@Table(
    name = "datasets",
    indexes = @Index(
        name = "idx_datasets_user_created",
        columnList = "user_id, created_at"
    )
)
public class Dataset {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 255)
    private String originalFilename;

    @Column(nullable = false)
    private Integer rowCount;

    @Column(nullable = false)
    private Integer columnCount;

    @Column(nullable = false)
    private Double qualityScore;

    @Lob
    @Column(columnDefinition = "LONGTEXT")
    private String profileJson;

    // Server-side path of the preserved original CSV file.
    @Column(name = "original_storage_path", length = 500)
    private String originalStoragePath;

    @Column(nullable = false)
    private LocalDateTime createdAt;

    // Nullable to preserve legacy rows without assigning them to a new account.
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(
        name = "user_id",
        foreignKey = @ForeignKey(name = "fk_datasets_user")
    )
    private User owner;

    protected Dataset() {
    }

    public Dataset(
            String originalFilename,
            Integer rowCount,
            Integer columnCount,
            Double qualityScore,
            String profileJson,
            User owner) {

        this.originalFilename = originalFilename;
        this.rowCount = rowCount;
        this.columnCount = columnCount;
        this.qualityScore = qualityScore;
        this.profileJson = profileJson;
        this.owner = owner;
        this.createdAt = LocalDateTime.now();
    }

    public Long getId() {
        return id;
    }

    public String getOriginalFilename() {
        return originalFilename;
    }

    public Integer getRowCount() {
        return rowCount;
    }

    public Integer getColumnCount() {
        return columnCount;
    }

    public Double getQualityScore() {
        return qualityScore;
    }

    public String getProfileJson() {
        return profileJson;
    }

    public String getOriginalStoragePath() {
        return originalStoragePath;
    }

    public void setOriginalStoragePath(String originalStoragePath) {
        this.originalStoragePath = originalStoragePath;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }
}
