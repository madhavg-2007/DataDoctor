package com.datadoctor.dataset;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

@Service
public class DatasetStorageService {

    private final Path storageRoot;

    public DatasetStorageService(
            @Value("${app.storage.root:../storage}") String storageRoot) {

        this.storageRoot = Path.of(storageRoot)
                .toAbsolutePath()
                .normalize();
    }

    public String storeOriginal(byte[] content) throws IOException {
        return storeOriginal(content, "csv");
    }

    public String storeOriginal(byte[] content, String extension)
            throws IOException {

        if (content == null || content.length == 0) {
            throw new IllegalArgumentException("Cannot store an empty file.");
        }

        Path originalsDirectory = storageRoot.resolve("originals");
        Files.createDirectories(originalsDirectory);

        String safeExtension = validateExtension(extension);
        String generatedFilename = UUID.randomUUID() + "." + safeExtension;

        Path destination = originalsDirectory.resolve(generatedFilename)
                .normalize();

        if (!destination.startsWith(originalsDirectory.normalize())) {
            throw new SecurityException("Invalid storage path.");
        }

        Files.write(
                destination,
                content,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
        );

        return "originals/" + generatedFilename;
    }

    public byte[] readOriginal(String relativePath) throws IOException {

        if (relativePath == null || relativePath.isBlank()) {
            throw new IllegalArgumentException("Original file path is missing.");
        }

        Path originalsDirectory = storageRoot.resolve("originals").normalize();
        Path target = storageRoot.resolve(relativePath).normalize();

        if (!target.startsWith(originalsDirectory)
                || !Files.isRegularFile(target)) {
            throw new SecurityException("Invalid or unavailable original file.");
        }

        return Files.readAllBytes(target);
    }

    public void deleteOriginal(String relativePath) throws IOException {

        if (relativePath == null || relativePath.isBlank()) {
            return;
        }

        Path originalsDirectory = storageRoot.resolve("originals").normalize();
        Path target = storageRoot.resolve(relativePath).normalize();

        if (!target.startsWith(originalsDirectory)) {
            throw new SecurityException("Invalid storage path.");
        }

        Files.deleteIfExists(target);
    }

    public String storeExport(byte[] content, String format)
            throws IOException {

        if (content == null || content.length == 0) {
            throw new IllegalArgumentException("Cannot store an empty export.");
        }

        String safeExtension = validateExtension(format);

        Path cleanedDirectory = storageRoot.resolve("cleaned").normalize();
        Files.createDirectories(cleanedDirectory);

        String generatedFilename = UUID.randomUUID() + "." + safeExtension;
        Path destination = cleanedDirectory.resolve(generatedFilename)
                .normalize();

        if (!destination.startsWith(cleanedDirectory)) {
            throw new SecurityException("Invalid export storage path.");
        }

        Files.write(
                destination,
                content,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
        );

        return "cleaned/" + generatedFilename;
    }

    public byte[] readExport(String relativePath) throws IOException {

        Path target = resolveExportPath(relativePath);

        if (!Files.isRegularFile(target)) {
            throw new SecurityException("Export file is unavailable.");
        }

        return Files.readAllBytes(target);
    }

    public void deleteExport(String relativePath) throws IOException {

        if (relativePath == null || relativePath.isBlank()) {
            return;
        }

        Path target = resolveExportPath(relativePath);
        Files.deleteIfExists(target);
    }

    private Path resolveExportPath(String relativePath) {

        if (relativePath == null || relativePath.isBlank()) {
            throw new IllegalArgumentException("Export file path is missing.");
        }

        Path cleanedDirectory = storageRoot.resolve("cleaned").normalize();
        Path target = storageRoot.resolve(relativePath).normalize();

        if (!target.startsWith(cleanedDirectory)) {
            throw new SecurityException("Invalid export storage path.");
        }

        return target;
    }

    private String validateExtension(String extension) {

        if (extension == null) {
            throw new IllegalArgumentException("File format is required.");
        }

        String normalized = extension.toLowerCase().trim();

        if (!normalized.equals("csv") && !normalized.equals("xlsx")) {
            throw new IllegalArgumentException(
                    "Only CSV and XLSX formats are supported."
            );
        }

        return normalized;
    }
}
