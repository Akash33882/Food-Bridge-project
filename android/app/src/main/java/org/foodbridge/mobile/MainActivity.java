package org.foodbridge.mobile;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.DownloadManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.ClipData;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.ConnectivityManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.MediaStore;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.GeolocationPermissions;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private static final int PICK_FILE = 17, LOCATE = 18, NOTICES = 19;
    private static final String CHANNEL = "foodbridge-updates";
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private WebView web;
    private TextView connection, problem;
    private View offline;
    private URI backend;
    private ValueCallback<Uri[]> chooser;
    private Uri camera;
    private GeolocationPermissions.Callback locationCallback;
    private String locationOrigin;
    private long lastNotification;
    private boolean resumed;

    private final Runnable notifications = new Runnable() {
        @Override public void run() {
            if (resumed) {
                checkNotifications();
                handler.postDelayed(this, 30000);
            }
        }
    };

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        setContentView(R.layout.activity_main);
        web = findViewById(R.id.web);
        connection = findViewById(R.id.connection);
        problem = findViewById(R.id.problem);
        offline = findViewById(R.id.offline);
        NotificationManager manager = getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL, "Food Bridge updates",
            NotificationManager.IMPORTANCE_DEFAULT));
        findViewById(R.id.settings).setOnClickListener(v -> connectionSettings());
        findViewById(R.id.retry).setOnClickListener(v -> connect());
        configureWebView();
        String savedOrigin = getPreferences(MODE_PRIVATE).getString("origin", BuildConfig.DEBUG ? "http://10.0.2.2:8000" : "");
        if (!savedOrigin.isEmpty()) {
            try { backend = BackendOrigin.parse(savedOrigin, BuildConfig.DEBUG); }
            catch (IllegalArgumentException ignored) { backend = null; }
        }
        connect();
    }

    private void configureWebView() {
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setSupportMultipleWindows(false);
        settings.setSafeBrowsingEnabled(true);
        settings.setUserAgentString(settings.getUserAgentString() + " FoodBridge/1.0");
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                URI link = URI.create(request.getUrl().toString());
                if (allowed(link)) return false;
                if (request.isForMainFrame() && request.hasGesture()) {
                    if ("tel".equals(link.getScheme()) && link.getRawSchemeSpecificPart().matches("(?:\\+91)?[6-9][0-9]{9}")) {
                        try { startActivity(new Intent(Intent.ACTION_DIAL, request.getUrl())); }
                        catch (android.content.ActivityNotFoundException ignored) {
                            Toast.makeText(MainActivity.this, "Copy the donor’s number from the pickup card.", Toast.LENGTH_SHORT).show();
                        }
                    } else if ("https".equals(link.getScheme()) && "www.openstreetmap.org".equals(link.getHost())) {
                        startActivity(new Intent(Intent.ACTION_VIEW, request.getUrl()));
                    }
                }
                return true;
            }
            @Override public void onPageFinished(WebView view, String url) {
                if (allowed(URI.create(url)) && offline.getVisibility() != View.VISIBLE) {
                    connection.setText("Food Bridge • connected");
                }
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) showOffline("The Food Bridge server cannot be reached.");
            }
            @Override public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse error) {
                if (request.isForMainFrame() && "/".equals(request.getUrl().getPath())) {
                    showOffline("Check the configured Food Bridge server address.");
                }
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (chooser != null) chooser.onReceiveValue(null);
                chooser = callback;
                openPicker(params);
                return true;
            }
            @Override public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback callback) {
                if (!allowed(URI.create(origin))) { callback.invoke(origin,false,false); return; }
                if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
                        || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
                    callback.invoke(origin,true,false);
                } else {
                    locationCallback = callback; locationOrigin = origin;
                    requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, LOCATE);
                }
            }
        });
        web.setDownloadListener((url, agent, disposition, mime, length) -> download(url, agent, disposition, mime));
    }

    private boolean allowed(URI candidate) { return BackendOrigin.contains(backend, candidate); }

    private void connect() {
        if (backend == null) { showOffline("Set the backend address in Connection."); return; }
        ConnectivityManager networks = getSystemService(ConnectivityManager.class);
        if (networks.getActiveNetwork() == null) { showOffline("Connect to the local network and try again."); return; }
        offline.setVisibility(View.GONE);
        connection.setText("Food Bridge • connecting");
        web.loadUrl(backend.toString() + "/");
    }

    private void showOffline(String message) {
        problem.setText(message);
        offline.setVisibility(View.VISIBLE);
        connection.setText("Food Bridge • offline");
    }

    private void connectionSettings() {
        EditText input = new EditText(this);
        input.setSingleLine(true);
        input.setHint(BuildConfig.DEBUG ? "http://10.0.2.2:8000" : "https://foodbridge.example");
        if (backend != null) input.setText(backend.toString());
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("Food Bridge connection").setView(input)
            .setPositiveButton("Connect", null).setNegativeButton("Cancel", null)
            .setNeutralButton("Notifications", (d,w) -> {
                if (Build.VERSION.SDK_INT >= 33) requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, NOTICES);
            }).create();
        dialog.setOnShowListener(event -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            try {
                URI candidate = BackendOrigin.parse(input.getText().toString(), BuildConfig.DEBUG);
                if (!candidate.equals(backend)) {
                    web.stopLoading();
                    web.clearHistory();
                    lastNotification = 0;
                    CookieManager.getInstance().removeAllCookies(ignored -> {
                        backend = candidate;
                        getPreferences(MODE_PRIVATE).edit().putString("origin", backend.toString()).apply();
                        connect();
                    });
                } else connect();
                dialog.dismiss();
            } catch (IllegalArgumentException error) { input.setError("Use HTTPS or a private IP in a debug build."); }
        }));
        dialog.show();
    }

    private void clearCamera() {
        if (camera != null) getContentResolver().delete(camera, null, null);
        camera = null;
    }

    private void openPicker(WebChromeClient.FileChooserParams params) {
        clearCamera();
        Intent files = params.createIntent();
        Intent picker = Intent.createChooser(files, "Choose a Food Bridge upload");
        boolean images = false;
        for (String mime : params.getAcceptTypes()) if (mime.contains("image/")) images = true;
        if (images && Build.VERSION.SDK_INT >= 29) {
            Intent take = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
            if (take.resolveActivity(getPackageManager()) != null) {
                ContentValues info = new ContentValues();
                info.put(MediaStore.Images.Media.DISPLAY_NAME, "foodbridge-" + System.currentTimeMillis() + ".jpg");
                info.put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg");
                info.put(MediaStore.Images.Media.IS_PENDING, 1);
                camera = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, info);
                if (camera != null) {
                    take.putExtra(MediaStore.EXTRA_OUTPUT, camera);
                    take.setClipData(ClipData.newRawUri("Food Bridge camera", camera));
                    take.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    picker.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{take});
                }
            }
        }
        try { startActivityForResult(picker, PICK_FILE); }
        catch (RuntimeException error) { chooser.onReceiveValue(null); chooser = null; clearCamera(); }
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request,result,data);
        if (request != PICK_FILE || chooser == null) return;
        Uri[] chosen = WebChromeClient.FileChooserParams.parseResult(result,data);
        if (result == RESULT_OK && data != null && data.getClipData() != null) {
            ClipData clips = data.getClipData();
            chosen = new Uri[clips.getItemCount()];
            for (int i = 0; i < chosen.length; i++) chosen[i] = clips.getItemAt(i).getUri();
        }
        if (result == RESULT_OK && chosen == null && camera != null) chosen = new Uri[]{camera};
        if (chosen == null || chosen.length == 0 || !chosen[0].equals(camera)) clearCamera();
        chooser.onReceiveValue(chosen);
        chooser = null;
    }

    @Override public void onRequestPermissionsResult(int request,String[] permissions,int[] result) {
        super.onRequestPermissionsResult(request,permissions,result);
        if (request == LOCATE && locationCallback != null) {
            boolean granted = false;
            for (int value : result) if (value == PackageManager.PERMISSION_GRANTED) granted = true;
            locationCallback.invoke(locationOrigin,granted,false);
            locationCallback = null;
        }
    }

    private void download(String url,String agent,String disposition,String mime) {
        if (!allowed(URI.create(url))) return;
        try {
            DownloadManager.Request request = new DownloadManager.Request(Uri.parse(url));
            String cookie = CookieManager.getInstance().getCookie(url);
            if (cookie != null) request.addRequestHeader("Cookie",cookie);
            if (agent != null) request.addRequestHeader("User-Agent",agent);
            request.setMimeType(mime);
            request.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            String name = URLUtil.guessFileName(url,disposition,mime).replaceAll("[^A-Za-z0-9._-]","_");
            request.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS,name);
            getSystemService(DownloadManager.class).enqueue(request);
        } catch (RuntimeException error) {
            Toast.makeText(this,"Download could not be started.",Toast.LENGTH_LONG).show();
        }
    }

    private void checkNotifications() {
        if (backend == null || Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return;
        final String url = backend + "/api/v1/notifications";
        final String cookie = CookieManager.getInstance().getCookie(url);
        if (cookie == null) { lastNotification = 0; return; }
        executor.execute(() -> {
            HttpURLConnection request = null;
            try {
                request = (HttpURLConnection) URI.create(url).toURL().openConnection();
                request.setInstanceFollowRedirects(false);
                request.setConnectTimeout(4000);
                request.setReadTimeout(4000);
                request.setRequestProperty("Cookie",cookie);
                if (request.getResponseCode() != 200) return;
                try (InputStream stream = request.getInputStream(); ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {
                    byte[] buffer = new byte[4096];
                    int size;
                    while ((size = stream.read(buffer)) != -1 && bytes.size() < 100000) bytes.write(buffer,0,size);
                    JSONArray items = new JSONObject(new String(bytes.toByteArray(), StandardCharsets.UTF_8)).getJSONArray("items");
                    if (items.length() > 0) {
                        JSONObject row = items.getJSONObject(0);
                        long id = row.getLong("id");
                        handler.post(() -> {
                            if (id > lastNotification && lastNotification != 0 && row.isNull("read_at")) {
                                int flags = android.app.PendingIntent.FLAG_UPDATE_CURRENT | android.app.PendingIntent.FLAG_IMMUTABLE;
                                android.app.PendingIntent open = android.app.PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class),flags);
                                Notification message = new Notification.Builder(this,CHANNEL).setSmallIcon(R.drawable.foodbridge)
                                    .setContentTitle("Food Bridge").setContentText("You have a new update.")
                                    .setContentIntent(open).setAutoCancel(true).build();
                                getSystemService(NotificationManager.class).notify(1,message);
                            }
                            lastNotification = Math.max(lastNotification,id);
                        });
                    }
                }
            } catch (Exception ignored) {
                // The foreground web interface reports connectivity and session errors.
            } finally {
                if (request != null) request.disconnect();
            }
        });
    }
    @Override protected void onResume() { super.onResume(); resumed = true; handler.post(notifications); }
    @Override protected void onPause() {
        resumed = false; handler.removeCallbacks(notifications); CookieManager.getInstance().flush(); super.onPause();
    }
    @Override public void onBackPressed() { if (web.canGoBack()) web.goBack(); else super.onBackPressed(); }
    @Override protected void onDestroy() {
        clearCamera();
        if (chooser != null) chooser.onReceiveValue(null);
        executor.shutdownNow();
        web.destroy();
        super.onDestroy();
    }
}
