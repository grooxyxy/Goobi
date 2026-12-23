package id.goobi.raut;

import java.io.File;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Arrays;
import java.util.UUID;

public final class PendingExportTest {
    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        File directory = new File("dist", "raut-pending-export-test-" + UUID.randomUUID());
        require(directory.mkdirs(), "Could not create test directory");
        try {
            byte[] payload = new byte[1_500_000];
            for (int i = 0; i < payload.length; ++i) payload[i] = (byte)i;
            String handle = PendingExport.persist(directory, payload);
            require(PendingExport.isSafeHandle(handle), "Persisted handle must be opaque and safe");
            require(handle.length() < 64, "Saved state must only contain a small handle");

            // Passing only the handle models restoring Activity state after picker recreation.
            String restoredHandle = new String(handle);
            ByteArrayOutputStream destination = new ByteArrayOutputStream();
            PendingExport.copyTo(directory, restoredHandle, destination);
            require(Arrays.equals(payload, destination.toByteArray()),
                    "Restored picker result must still read the original export bytes");
            require(PendingExport.delete(directory, restoredHandle), "Completion must remove the export file");
            require(!PendingExport.delete(directory, restoredHandle), "Completion cleanup is idempotent");

            String cancelledHandle = PendingExport.persist(directory, payload);
            require(PendingExport.delete(directory, cancelledHandle), "Cancellation must remove the export file");
            require(!PendingExport.isSafeHandle("../" + handle), "Reject path segments in handles");
            try {
                PendingExport.delete(directory, "../" + handle);
                throw new AssertionError("Expected invalid handle to be rejected");
            } catch (IOException expected) {}
            require(directory.list().length == 0, "No pending files after completion or cancellation");
            System.out.println("Pending export: restore-by-handle, completion/cancel cleanup, safe handle OK");
        } finally {
            File[] leftovers = directory.listFiles();
            if (leftovers != null) for (File file : leftovers) file.delete();
            directory.delete();
        }
    }
}
