package dev.marcel.e46;

import android.content.Context;
import android.system.ErrnoException;
import android.system.Os;
import android.webkit.CookieManager;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** The Rust server, running inside this process on a port only this phone can reach. */
final class Server {
    static { System.loadLibrary("e46app"); }

    private static String address;

    private static native int nativeStart(String dataDir, String password) throws IOException;

    /** Starts it on the first call and signs the WebView in. Blocking. */
    static synchronized String start(Context context) throws IOException {
        if (address != null) return address;
        try {
            Os.setenv("TMPDIR", context.getCacheDir().getPath(), true);
        } catch (ErrnoException e) {
            throw new IOException(e);
        }
        File data = new File(context.getFilesDir(), "data");
        if (!data.exists()) firstRun(context, data);
        // Other apps can reach 127.0.0.1 as well, hence a new random password on each start.
        String password = randomPassword();
        String url = "http://127.0.0.1:" + nativeStart(data.getPath(), password);
        signIn(url, password);
        address = url;
        return url;
    }

    /** Unpacks the starting data; the rename at the end makes it all or nothing. */
    private static void firstRun(Context context, File data) throws IOException {
        File staging = new File(context.getFilesDir(), "data.new");
        delete(staging);
        if (!staging.mkdirs()) throw new IOException("Cannot create " + staging);
        try (InputStream raw = context.getAssets().open("initial.zip"); ZipInputStream zip = new ZipInputStream(raw)) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                File file = new File(staging, e.getName());
                if (!file.getCanonicalPath().startsWith(staging.getCanonicalPath() + File.separator)) throw new IOException("Bad entry " + e.getName());
                if (e.isDirectory()) { file.mkdirs(); continue; }
                file.getParentFile().mkdirs();
                try (OutputStream out = new FileOutputStream(file)) { copy(zip, out); }
            }
        } catch (FileNotFoundException e) {
            // Built without starting data: the server creates an empty database.
        }
        if (!staging.renameTo(data)) throw new IOException("Cannot create " + data);
    }

    private static void signIn(String url, String password) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url + "/api/login").openConnection();
        c.setRequestMethod("POST");
        c.setDoOutput(true);
        c.setRequestProperty("Content-Type", "application/json");
        try (OutputStream out = c.getOutputStream()) {
            out.write(("{\"password\":\"" + password + "\"}").getBytes(StandardCharsets.UTF_8));
        }
        String cookie = c.getHeaderField("Set-Cookie");
        if (c.getResponseCode() / 100 != 2 || cookie == null) throw new IOException("Sign-in failed (" + c.getResponseCode() + ")");
        c.disconnect();
        CookieManager.getInstance().setCookie(url, cookie);
    }

    private static String randomPassword() {
        byte[] bytes = new byte[24];
        new SecureRandom().nextBytes(bytes);
        StringBuilder s = new StringBuilder();
        for (byte b : bytes) s.append(String.format("%02x", b));
        return s.toString();
    }

    static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] buffer = new byte[1 << 16];
        for (int n; (n = in.read(buffer)) > 0; ) out.write(buffer, 0, n);
    }

    static void delete(File f) {
        File[] children = f.listFiles();
        if (children != null) for (File c : children) delete(c);
        f.delete();
    }

    private Server() {}
}
