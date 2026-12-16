package net.zocash.app;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;

/**
 * Mòd tan reyèl san sèvis premye plan (Play Store pa aksepte FOREGROUND_SERVICE_DATA_SYNC):
 * lè admin aktive l, app la tcheke notifikasyon yo chak kèk segonn TANT LI LOUVRI.
 * Lè app la fèmen, JobScheduler (NotifyJob) kontinye tcheke chak 15 minit.
 */
final class RealtimeService {
    private static final Handler H = new Handler(Looper.getMainLooper());
    private static boolean running = false;
    private static Context ctx;
    private static final Runnable TICK = new Runnable() {
        @Override public void run() {
            if (!running || ctx == null) return;
            if (!Prefs.realtime(ctx) || Prefs.token(ctx).isEmpty()) { running = false; return; }
            new Thread(new Runnable() { @Override public void run() { Api.poll(ctx); } }).start();
            H.postDelayed(this, Prefs.interval(ctx) * 1000L);
        }
    };

    private RealtimeService() { }

    /** Rele lè app la parèt (onResume) oswa lè paramèt yo chanje. */
    static void sync(Context c) {
        ctx = c.getApplicationContext();
        H.removeCallbacks(TICK);
        running = Prefs.realtime(ctx) && !Prefs.token(ctx).isEmpty();
        if (running) H.postDelayed(TICK, Prefs.interval(ctx) * 1000L);
    }

    /** Rele lè app la ale an background (onPause). */
    static void stop() {
        running = false;
        H.removeCallbacks(TICK);
    }
}
