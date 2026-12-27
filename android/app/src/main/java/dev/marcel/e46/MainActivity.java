package dev.marcel.e46;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.ImageDecoder;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.CookieManager;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;

import androidx.core.content.FileProvider;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** One full-screen WebView on the built-in server, plus what a web page cannot do: camera, saving files, links to other apps. */
public final class MainActivity extends Activity {
    private static final int PICK = 1, SAVE = 2;
    private static final String FILES = "dev.marcel.e46.files";

    private final ExecutorService background = Executors.newSingleThreadExecutor();
    private FrameLayout root;
    private WebView web;
    private ValueCallback<Uri[]> chooser;
    private File shot;
    private String saveUrl;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);
        root.setBackgroundColor(getColor(R.color.ground));
        setContentView(root);
        getWindow().setDecorFitsSystemWindows(false);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            android.graphics.Insets i = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            v.setPadding(i.left, i.top, i.right, i.bottom);
            return WindowInsets.CONSUMED;
        });
        boolean night = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
        int bars = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
        root.getWindowInsetsController().setSystemBarsAppearance(night ? 0 : bars, bars);

        String section = state == null ? "" : state.getString("section", "");
        background.execute(() -> {
            try {
                String url = Server.start(getApplicationContext());
                runOnUiThread(() -> open(url, section));
            } catch (IOException | RuntimeException | LinkageError e) {
                runOnUiThread(() -> fail(e));
            }
        });
    }

    private void open(String url, String section) {
        if (isDestroyed()) return;
        web = new WebView(this);
        web.setBackgroundColor(getColor(R.color.ground));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(false);
        s.setTextZoom(100);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                if (r.getUrl().toString().startsWith(url + "/")) return false;
                view(r.getUrl());
                return true;
            }

            @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
                recreate();   // Android took the memory back: start the page again
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> callback, FileChooserParams p) {
                if (chooser != null) chooser.onReceiveValue(null);
                chooser = callback;
                pick(p);
                return true;
            }
        });
        web.setDownloadListener((link, agent, disposition, type, length) -> save(link, URLUtil.guessFileName(link, disposition, type), type));
        root.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        web.loadUrl(url + "/" + section);
    }

    private void fail(Throwable e) {
        TextView t = new TextView(this);
        t.setGravity(Gravity.CENTER);
        t.setPadding(48, 48, 48, 48);
        t.setText("The app could not start.\n\n" + e.getMessage());
        root.addView(t);
    }

    private void view(Uri uri) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (ActivityNotFoundException e) {
            say("No app can open this link");
        }
    }

    // ---- photos and backups in ----

    private void pick(WebChromeClient.FileChooserParams p) {
        boolean images = p.getAcceptTypes().length > 0 && p.getAcceptTypes()[0].startsWith("image/");
        Intent get = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType(images ? "image/*" : "*/*");
        get.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, p.getMode() == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE);
        Intent choose = Intent.createChooser(get, null);
        shot = null;
        if (images) {
            File dir = new File(getCacheDir(), "shots");
            Server.delete(dir);
            dir.mkdirs();
            shot = new File(dir, "photo-" + System.currentTimeMillis() + ".jpg");
            Uri uri = FileProvider.getUriForFile(this, FILES, shot);
            Intent camera = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, uri);
            camera.setClipData(ClipData.newRawUri(null, uri));
            camera.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            choose.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[] {camera});
        }
        try {
            startActivityForResult(choose, PICK);
        } catch (ActivityNotFoundException e) {
            answer(null);
            say("No app can pick files");
        }
    }

    private void picked(int result, Intent data) {
        List<Uri> uris = new ArrayList<>();
        if (result == RESULT_OK) {
            if (data != null && data.getClipData() != null) {
                for (int i = 0; i < data.getClipData().getItemCount(); i++) {
                    Uri u = data.getClipData().getItemAt(i).getUri();
                    if (u != null) uris.add(u);
                }
            } else if (data != null && data.getData() != null) uris.add(data.getData());
            if (uris.isEmpty() && shot != null && shot.length() > 0) uris.add(FileProvider.getUriForFile(this, FILES, shot));
        }
        background.execute(() -> {
            List<Uri> ready = new ArrayList<>();
            for (Uri u : uris) {
                try {
                    ready.add(asJpeg(u));
                } catch (IOException | RuntimeException e) {
                    runOnUiThread(() -> say("One photo could not be read"));
                }
            }
            runOnUiThread(() -> answer(ready.isEmpty() ? null : ready.toArray(new Uri[0])));
        });
    }

    /** The server takes JPEG, PNG and WebP. Phones also save HEIC, which only Android can decode here. */
    private Uri asJpeg(Uri uri) throws IOException {
        String type = getContentResolver().getType(uri);
        if (type == null || !(type.startsWith("image/hei") || type.equals("image/avif"))) return uri;
        Bitmap image = ImageDecoder.decodeBitmap(ImageDecoder.createSource(getContentResolver(), uri), (d, info, src) -> d.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE));
        File file = File.createTempFile("photo-", ".jpg", new File(getCacheDir(), "shots"));
        try (OutputStream out = new FileOutputStream(file)) { image.compress(Bitmap.CompressFormat.JPEG, 93, out); }
        image.recycle();
        return FileProvider.getUriForFile(this, FILES, file);
    }

    private void answer(Uri[] uris) {
        if (chooser != null) chooser.onReceiveValue(uris);
        chooser = null;
    }

    // ---- backup and CSV out ----

    private void save(String url, String name, String type) {
        saveUrl = url;
        Intent create = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(name.endsWith(".csv") ? "text/csv" : type).putExtra(Intent.EXTRA_TITLE, name);
        try {
            startActivityForResult(create, SAVE);
        } catch (ActivityNotFoundException e) {
            say("No app can save files");
        }
    }

    private void write(String url, Uri target) {
        background.execute(() -> {
            String done = "File saved";
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
                c.setRequestProperty("Cookie", CookieManager.getInstance().getCookie(url));
                try (InputStream in = c.getInputStream(); OutputStream out = getContentResolver().openOutputStream(target, "wt")) { Server.copy(in, out); }
            } catch (IOException | RuntimeException e) {
                done = "The file was not saved: " + e.getMessage();
            }
            String text = done;
            runOnUiThread(() -> say(text));
        });
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (request == PICK) picked(result, data);
        else if (request == SAVE && result == RESULT_OK && data != null && saveUrl != null) write(saveUrl, data.getData());
    }

    // ---- lifecycle ----

    @SuppressWarnings("deprecation")   // the callback API only starts at Android 13; the manifest keeps this one working on 16
    @Override public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        String fragment = web == null || web.getUrl() == null ? null : Uri.parse(web.getUrl()).getFragment();
        if (fragment != null) out.putString("section", "#" + fragment);
    }

    @Override protected void onPause() { super.onPause(); if (web != null) web.onPause(); CookieManager.getInstance().flush(); }
    @Override protected void onResume() { super.onResume(); if (web != null) web.onResume(); }

    @Override protected void onDestroy() {
        answer(null);
        background.shutdown();
        if (web != null) { root.removeView(web); web.destroy(); }
        super.onDestroy();
    }

    private void say(String text) { Toast.makeText(this, text, Toast.LENGTH_LONG).show(); }
}
