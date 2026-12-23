package id.goobi.raut;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.util.regex.Pattern;

/** Private, bounded storage for export bytes that must outlive an Activity recreation. */
final class PendingExport {
    private static final int MAX_BYTES = 16_000_000;
    private static final Pattern SAFE_HANDLE = Pattern.compile("raut-export-[a-zA-Z0-9_-]{1,40}\\.bin");

    private PendingExport() {}

    static boolean isSafeHandle(String handle) {
        return handle != null && SAFE_HANDLE.matcher(handle).matches();
    }

    static String persist(File directory, byte[] bytes) throws IOException {
        if (directory == null || bytes == null || bytes.length > MAX_BYTES) throw new IOException("Invalid export");
        File file = File.createTempFile("raut-export-", ".bin", directory);
        try (FileOutputStream output = new FileOutputStream(file)) {
            if (!isSafeHandle(file.getName())) throw new IOException("Invalid export handle");
            output.write(bytes);
            output.getFD().sync();
            return file.getName();
        } catch (IOException e) {
            file.delete();
            throw e;
        }
    }

    static void copyTo(File directory, String handle, OutputStream output) throws IOException {
        File file = file(directory, handle);
        if (!file.isFile() || file.length() > MAX_BYTES) throw new IOException("Export is unavailable");
        Files.copy(file.toPath(), output);
    }

    static boolean delete(File directory, String handle) throws IOException {
        return Files.deleteIfExists(file(directory, handle).toPath());
    }

    private static File file(File directory, String handle) throws IOException {
        if (directory == null || !isSafeHandle(handle)) throw new IOException("Invalid export handle");
        return new File(directory, handle);
    }
}
