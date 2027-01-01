package com.viggo.app;

import android.Manifest;
import android.app.Activity;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.webkit.WebViewAssetLoader;

import org.json.JSONObject;

/**
 * Viggo для Android.
 *
 * Интерфейс (вход, чат, настройки) лежит внутри APK в папке assets и открывается
 * по адресу https://appassets.androidplatform.net/assets/index.html — сайт не загружается.
 * С сервером приложение общается только через API (адрес задаётся при сборке).
 * Ссылки наружу (Telegram и т. п.) открываются в отдельном приложении, а не внутри Viggo.
 */
public class MainActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private static final String START = "https://" + HOST + "/assets/index.html";

    private static final int PICK_FILES = 1;
    private static final int ASK_MIC = 2;

    private WebView web;
    private ValueCallback<Uri[]> fileCallback;
    private PermissionRequest pendingMic;
    private volatile boolean unloaded;  // мост читает его из другого потока
    private static final int ASK_NOTIFY = 7;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        UpdateWorker.schedule(this);  // уведомление телефона о новой версии
        ReminderWorker.schedule(this, false);  // задача дня, если ученик её не выключил
        askNotifications();
        web = new WebView(this);
        web.setBackgroundColor(0xFF0A0A0B);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // вход и настройки хранятся на устройстве
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setSupportMultipleWindows(false);
        s.setMediaPlaybackRequiresUserGesture(true);
        // Мост для настроек задачи дня. Страницы в WebView — только свои (assets), чужие ссылки открываются снаружи
        web.addJavascriptInterface(new Bridge(), "ViggoAndroid");
        // Только тестовая сборка (debuggable): WebView можно проверить через DevTools. В релизе выключено.
        if ((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0) WebView.setWebContentsDebuggingEnabled(true);

        final WebViewAssetLoader assets = new WebViewAssetLoader.Builder()
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();

        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return assets.shouldInterceptRequest(request.getUrl());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                if (HOST.equals(url.getHost())) return false;  // свои экраны
                openOutside(url);
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            // Кнопка «Прикрепить»: системный выбор фото и файлов
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = callback;
                Intent pick = params.createIntent();
                pick.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                try {
                    startActivityForResult(Intent.createChooser(pick, "Прикрепить"), PICK_FILES);
                } catch (ActivityNotFoundException e) {
                    fileCallback = null;
                    return false;
                }
                return true;
            }

            // Голосовые: страница просит микрофон — спрашиваем разрешение у человека
            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                boolean audioOnly = true;
                for (String r : request.getResources()) {
                    if (!PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(r)) audioOnly = false;
                }
                if (!audioOnly || !HOST.equals(request.getOrigin().getHost())) {
                    request.deny();
                    return;
                }
                if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                    request.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
                } else {
                    pendingMic = request;
                    requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, ASK_MIC);
                }
            }
        });

        boolean daily = opensDaily(getIntent());
        getIntent().removeExtra(ReminderWorker.EXTRA_OPEN);  // при пересоздании экрана задачу дня заново не открываем
        // Сохранённое состояние есть, только если свёрнутое приложение выгрузил сам телефон; после закрытия его нет
        unloaded = savedInstanceState != null && !daily;
        if (unloaded) web.restoreState(savedInstanceState);
        else web.loadUrl(daily ? START + "#daily" : START);
    }

    /** Нажали уведомление «Задача дня», когда приложение уже открыто. */
    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (web != null && opensDaily(intent)) {
            web.evaluateJavascript("location.hash = 'daily';", null);
        }
    }

    private static boolean opensDaily(Intent intent) {
        return intent != null && ReminderWorker.OPEN_DAILY.equals(intent.getStringExtra(ReminderWorker.EXTRA_OPEN));
    }

    /** Что интерфейс приложения может сказать телефону про задачу дня. Только настройки, без токенов. */
    private class Bridge {
        /** Приложение было свёрнуто и телефон выгрузил его из памяти (ученик его не закрывал). Отвечает «да» один раз. */
        @JavascriptInterface
        public boolean wasUnloaded() {
            boolean was = unloaded;
            unloaded = false;
            return was;
        }

        @JavascriptInterface
        public void setReminder(boolean on, int hourOfDay, String title, String text) {
            int hour = Math.max(0, Math.min(23, hourOfDay));
            android.content.SharedPreferences.Editor e = ReminderWorker.prefs(MainActivity.this).edit()
                    .putBoolean("reminder_on", on)
                    .putInt("reminder_hour", hour);
            if (title != null && !title.isEmpty()) e.putString("reminder_title", clip(title, 60));
            if (text != null && !text.isEmpty()) e.putString("reminder_text", clip(text, 200));
            android.content.SharedPreferences p = ReminderWorker.prefs(MainActivity.this);
            boolean changed = p.getBoolean("reminder_on", false) != on
                    || p.getInt("reminder_hour", ReminderWorker.DEFAULT_HOUR) != hour;
            e.apply();
            ReminderWorker.schedule(MainActivity.this, changed);
        }

        /** Ученик сегодня уже занимался: сегодняшнее напоминание не нужно. */
        @JavascriptInterface
        public void studiedToday() {
            ReminderWorker.prefs(MainActivity.this).edit().putString("studied_day", ReminderWorker.today()).apply();
        }

        /** Выход из аккаунта: напоминания выключаются, текст с темой стирается. */
        @JavascriptInterface
        public void clearReminder() {
            ReminderWorker.prefs(MainActivity.this).edit()
                    .putBoolean("reminder_on", false).remove("reminder_title").remove("reminder_text").apply();
            ReminderWorker.schedule(MainActivity.this, true);
        }

        /** «Продолжить с Google»: окно выбора аккаунта поверх Viggo, без браузера. */
        @JavascriptInterface
        public void googleSignIn(String clientId, String state) {
            runOnUiThread(() -> GoogleSignIn.start(MainActivity.this, clientId, state, new GoogleSignIn.Result() {
                @Override
                public void token(String idToken) {
                    callPage("token", JSONObject.quote(state) + "," + JSONObject.quote(idToken));
                }

                @Override
                public void fail(boolean cancelled) {
                    callPage("fail", JSONObject.quote(state) + "," + cancelled);
                }
            }));
        }

        @JavascriptInterface
        public boolean notificationsAllowed() {
            if (android.os.Build.VERSION.SDK_INT < 33) {
                android.app.NotificationManager nm = (android.app.NotificationManager) getSystemService(NOTIFICATION_SERVICE);
                return nm == null || nm.areNotificationsEnabled();
            }
            return checkSelfPermission("android.permission.POST_NOTIFICATIONS") == PackageManager.PERMISSION_GRANTED;
        }

        /** Ученик включил задачу дня: спросить разрешение на уведомления (Android 13+). */
        @JavascriptInterface
        public void askNotifications() {
            if (android.os.Build.VERSION.SDK_INT < 33 || notificationsAllowed()) return;
            runOnUiThread(() -> requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, ASK_NOTIFY));
        }
    }

    private void callPage(String method, String args) {
        if (web != null) web.evaluateJavascript("window.ViggoGoogle && ViggoGoogle." + method + "(" + args + ");", null);
    }

    private static String clip(String s, int max) {
        return s.length() <= max ? s : s.substring(0, max);
    }

    private void openOutside(Uri url) {
        String scheme = url.getScheme();
        if (!"https".equals(scheme) && !"http".equals(scheme) && !"tg".equals(scheme) && !"mailto".equals(scheme)) return;
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, url));
        } catch (ActivityNotFoundException ignored) {
            // на устройстве нет приложения для такой ссылки
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != PICK_FILES || fileCallback == null) return;
        Uri[] result = null;
        if (resultCode == RESULT_OK && data != null) {
            if (data.getClipData() != null) {
                int n = data.getClipData().getItemCount();
                result = new Uri[n];
                for (int i = 0; i < n; i++) result[i] = data.getClipData().getItemAt(i).getUri();
            } else if (data.getData() != null) {
                result = new Uri[]{data.getData()};
            }
        }
        fileCallback.onReceiveValue(result);
        fileCallback = null;
    }

    /** Android 13+: разрешение на уведомления спрашиваем один раз. */
    private void askNotifications() {
        if (android.os.Build.VERSION.SDK_INT < 33) return;
        if (checkSelfPermission("android.permission.POST_NOTIFICATIONS") == PackageManager.PERMISSION_GRANTED) return;
        android.content.SharedPreferences prefs = getSharedPreferences("viggo", MODE_PRIVATE);
        if (prefs.getBoolean("asked_notifications", false)) return;
        prefs.edit().putBoolean("asked_notifications", true).apply();
        requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, ASK_NOTIFY);
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode != ASK_MIC || pendingMic == null) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) {
            pendingMic.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
        } else {
            pendingMic.deny();
        }
        pendingMic = null;
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
            return;
        }
        // С Android 12 «Назад» только прячет приложение: предупреждаем чат, чтобы при входе открылся новый
        if (web != null) web.evaluateJavascript("window.ViggoApp && ViggoApp.left && ViggoApp.left();", null);
        super.onBackPressed();
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        if (web != null) web.saveState(outState);
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
