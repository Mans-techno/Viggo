package com.viggo.app;

import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Build;

import androidx.annotation.NonNull;
import androidx.work.Constraints;
import androidx.work.ExistingPeriodicWorkPolicy;
import androidx.work.ExistingWorkPolicy;
import androidx.work.NetworkType;
import androidx.work.OneTimeWorkRequest;
import androidx.work.PeriodicWorkRequest;
import androidx.work.WorkManager;
import androidx.work.Worker;
import androidx.work.WorkerParameters;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.TimeUnit;

/**
 * Раз в несколько часов, даже когда Viggo закрыт, спрашивает сервер о новой версии
 * и показывает обычное уведомление телефона. Нажатие скачивает новую версию.
 * Об одной версии уведомляет один раз.
 */
public class UpdateWorker extends Worker {
    static final String API = "https://viggo-blue.vercel.app/api/app/version/";
    static final String CHANNEL = "updates";

    public UpdateWorker(@NonNull Context context, @NonNull WorkerParameters params) {
        super(context, params);
    }

    /** Запланировать проверки: сейчас и дальше каждые 6 часов, когда есть интернет. */
    static void schedule(Context ctx) {
        Constraints net = new Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build();
        WorkManager wm = WorkManager.getInstance(ctx);
        wm.enqueueUniquePeriodicWork("viggo-update", ExistingPeriodicWorkPolicy.KEEP,
                new PeriodicWorkRequest.Builder(UpdateWorker.class, 6, TimeUnit.HOURS).setConstraints(net).build());
        wm.enqueueUniqueWork("viggo-update-now", ExistingWorkPolicy.REPLACE,
                new OneTimeWorkRequest.Builder(UpdateWorker.class).setConstraints(net).build());
    }

    @NonNull
    @Override
    public Result doWork() {
        Context ctx = getApplicationContext();
        try {
            HttpURLConnection c = (HttpURLConnection) new URL(API).openConnection();
            c.setConnectTimeout(10000);
            c.setReadTimeout(10000);
            c.setRequestProperty("Accept", "application/json");
            if (c.getResponseCode() != 200) return Result.retry();
            StringBuilder sb = new StringBuilder();
            try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"))) {
                String line;
                while ((line = r.readLine()) != null) sb.append(line);
            }
            JSONObject j = new JSONObject(sb.toString());
            int latest = j.optInt("build", 0);
            String apk = j.isNull("android") ? (j.isNull("page") ? "" : j.optString("page", "")) : j.optString("android", "");
            if (latest <= installedBuild(ctx) || apk.isEmpty()) return Result.success();

            SharedPreferences prefs = ctx.getSharedPreferences("viggo", Context.MODE_PRIVATE);
            if (prefs.getInt("notified_build", 0) >= latest) return Result.success();
            notify(ctx, latest, apk);
            prefs.edit().putInt("notified_build", latest).apply();
            return Result.success();
        } catch (Exception e) {
            return Result.retry();
        }
    }

    static int installedBuild(Context ctx) {
        try {
            PackageInfo p = ctx.getPackageManager().getPackageInfo(ctx.getPackageName(), 0);
            return (int) (Build.VERSION.SDK_INT >= 28 ? p.getLongVersionCode() : p.versionCode);
        } catch (Exception e) {
            return Integer.MAX_VALUE;  // не знаем свою версию — не беспокоим
        }
    }

    static void notify(Context ctx, int build, String url) {
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(CHANNEL, "Обновления Viggo", NotificationManager.IMPORTANCE_DEFAULT);
            ch.setDescription("Сообщает, когда вышла новая версия");
            nm.createNotificationChannel(ch);
        }
        Intent open = new Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        PendingIntent pi = PendingIntent.getActivity(ctx, 1, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        android.app.Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new android.app.Notification.Builder(ctx, CHANNEL) : new android.app.Notification.Builder(ctx);
        b.setSmallIcon(R.drawable.ic_stat_viggo)
         .setContentTitle("Вышла новая версия Viggo")
         .setContentText("Нажми, чтобы скачать версию 0.3." + build + ". Чаты и вход сохранятся.")
         .setStyle(new android.app.Notification.BigTextStyle().bigText(
                 "Нажми, чтобы скачать версию 0.3." + build + " и установить поверх старой. Чаты и вход сохранятся."))
         .setColor(0xFF6EE7B7)
         .setContentIntent(pi)
         .setAutoCancel(true);
        try {
            nm.notify(1001, b.build());
        } catch (SecurityException ignored) {
            // уведомления запрещены пользователем
        }
    }
}
