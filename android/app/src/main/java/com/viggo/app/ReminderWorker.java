package com.viggo.app;

import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

import androidx.annotation.NonNull;
import androidx.work.ExistingWorkPolicy;
import androidx.work.OneTimeWorkRequest;
import androidx.work.WorkManager;
import androidx.work.Worker;
import androidx.work.WorkerParameters;

import java.text.SimpleDateFormat;
import java.util.Calendar;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

/**
 * Задача дня: раз в день в выбранный час телефон сам показывает уведомление — без серверных рассылок
 * и без Firebase. Текст уведомления (тема, где ученик ошибался) приложение обновляет при каждом
 * открытии через ViggoAndroid.setReminder(). Нажатие открывает Viggo сразу на задаче дня.
 * Если ученик уже занимался сегодня, уведомление не показываем.
 */
public class ReminderWorker extends Worker {
    static final String CHANNEL = "daily";
    static final String WORK = "viggo-daily";
    static final String EXTRA_OPEN = "open";
    static final String OPEN_DAILY = "daily";
    static final int DEFAULT_HOUR = 18;

    public ReminderWorker(@NonNull Context context, @NonNull WorkerParameters params) {
        super(context, params);
    }

    static SharedPreferences prefs(Context ctx) {
        return ctx.getSharedPreferences("viggo", Context.MODE_PRIVATE);
    }

    static String today() {
        return new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
    }

    /** Миллисекунды до ближайшего наступления часа hour по времени телефона. */
    static long delayUntil(int hour) {
        Calendar now = Calendar.getInstance();
        Calendar at = (Calendar) now.clone();
        at.set(Calendar.HOUR_OF_DAY, hour);
        at.set(Calendar.MINUTE, 0);
        at.set(Calendar.SECOND, 0);
        at.set(Calendar.MILLISECOND, 0);
        if (!at.after(now)) at.add(Calendar.DAY_OF_YEAR, 1);
        return at.getTimeInMillis() - now.getTimeInMillis();
    }

    /**
     * Запланировать следующее напоминание. replace = true — после смены часа или включения:
     * старое ожидание отменяется. При запуске приложения (replace = false) уже запланированное не трогаем.
     */
    static void schedule(Context ctx, boolean replace) {
        SharedPreferences p = prefs(ctx);
        WorkManager wm = WorkManager.getInstance(ctx);
        if (!p.getBoolean("reminder_on", false)) {
            wm.cancelUniqueWork(WORK);
            return;
        }
        int hour = p.getInt("reminder_hour", DEFAULT_HOUR);
        OneTimeWorkRequest next = new OneTimeWorkRequest.Builder(ReminderWorker.class)
                .setInitialDelay(delayUntil(hour), TimeUnit.MILLISECONDS)
                .build();
        wm.enqueueUniqueWork(WORK, replace ? ExistingWorkPolicy.REPLACE : ExistingWorkPolicy.KEEP, next);
    }

    @NonNull
    @Override
    public Result doWork() {
        Context ctx = getApplicationContext();
        SharedPreferences p = prefs(ctx);
        if (!p.getBoolean("reminder_on", false)) return Result.success();
        String day = today();
        // Сегодня уже занимался или уже напомнили — не беспокоим
        if (!day.equals(p.getString("studied_day", "")) && !day.equals(p.getString("reminded_day", ""))) {
            notify(ctx, p.getString("reminder_title", "Задача дня от Viggo"),
                    p.getString("reminder_text", "Одна короткая задача на пять минут — чтобы не терять темп."));
            p.edit().putString("reminded_day", day).apply();
        }
        // Следующее — завтра в тот же час (сама задача уже запущена, поэтому заменяем)
        OneTimeWorkRequest next = new OneTimeWorkRequest.Builder(ReminderWorker.class)
                .setInitialDelay(delayUntil(p.getInt("reminder_hour", DEFAULT_HOUR)), TimeUnit.MILLISECONDS)
                .build();
        WorkManager.getInstance(ctx).enqueueUniqueWork(WORK, ExistingWorkPolicy.APPEND_OR_REPLACE, next);
        return Result.success();
    }

    static void notify(Context ctx, String title, String text) {
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(CHANNEL, "Задача дня", NotificationManager.IMPORTANCE_DEFAULT);
            ch.setDescription("Раз в день — короткая задача по теме, где были ошибки");
            nm.createNotificationChannel(ch);
        }
        Intent open = new Intent(ctx, MainActivity.class)
                .putExtra(EXTRA_OPEN, OPEN_DAILY)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent pi = PendingIntent.getActivity(ctx, 2, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        android.app.Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new android.app.Notification.Builder(ctx, CHANNEL) : new android.app.Notification.Builder(ctx);
        b.setSmallIcon(R.drawable.ic_stat_viggo)
         .setContentTitle(title)
         .setContentText(text)
         .setStyle(new android.app.Notification.BigTextStyle().bigText(text))
         .setColor(0xFF6EE7B7)
         .setContentIntent(pi)
         .setAutoCancel(true);
        try {
            nm.notify(1002, b.build());
        } catch (SecurityException ignored) {
            // уведомления запрещены пользователем
        }
    }
}
