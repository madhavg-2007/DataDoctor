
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

        if (content == null || content.length == 0) {
            throw new IllegalArgumentException("Cannot store an empty file.");
        }

        Path originalsDirectory = storageRoot.resolve("originals");
        Files.createDirectories(originalsDirectory);

        String generatedFilename = UUID.randomUUID() + ".csv";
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

    if (!target.startsWith(originalsDirectory) ||
            !Files.isRegularFile(target)) {
        throw new SecurityException("Invalid or unavailable original file.");
    }

    return Files.readAllBytes(target);
}

    public void deleteOriginal(String relativePath) throws IOException {

        if (relativePath == null || relativePath.isBlank()) {
            return;
        }

        Path target = storageRoot.resolve(relativePath).normalize();

        if (!target.startsWith(storageRoot.resolve("originals").normalize())) {
            throw new SecurityException("Invalid storage path.");
        }

        Files.deleteIfExists(target);
    }
}
