package com.datadoctor.dataset;

import jakarta.persistence.*;
import java.time.LocalDateTime;

@Entity
@Table(name = "datasets")
public class Dataset {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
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
    @Column(nullable = false)
    private LocalDateTime createdAt;

    protected Dataset() {}

    public Dataset(String originalFilename, Integer rowCount, Integer columnCount,
                   Double qualityScore, String profileJson) {
        this.originalFilename = originalFilename;
        this.rowCount = rowCount;
        this.columnCount = columnCount;
        this.qualityScore = qualityScore;
        this.profileJson = profileJson;
        this.createdAt = LocalDateTime.now();
    }
    public Long getId() { return id; }
    public String getOriginalFilename() { return originalFilename; }
    public Integer getRowCount() { return rowCount; }
    public Integer getColumnCount() { return columnCount; }
    public Double getQualityScore() { return qualityScore; }
    public String getProfileJson() { return profileJson; }
    public LocalDateTime getCreatedAt() { return createdAt; }
}
