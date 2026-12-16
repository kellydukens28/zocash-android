package net.zocash.app;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.Context;
import android.content.pm.PackageManager;
import android.net.ConnectivityManager;
import android.net.Network;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import java.util.Locale;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

/** Ekran prensipal: WebView ZoCash + splash + paj san koneksyon + pon JavaScript pou notifikasyon. */
public class MainActivity extends Activity {
    private static final int REQ_FILE = 41;
    private static final int REQ_NOTIF = 42;

    private WebView web;
    private View splash;
    private WebView offline;
    private long pausedAt = 0L;
    private boolean ignoreNextResume = false;
    private ConnectivityManager.NetworkCallback netCb;
    private ProgressBar bar;
    private ValueCallback<Uri[]> fileCb;
    private boolean splashDone = false;
    private final Handler ui = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        Notifier.channels(this);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(getColor(R.color.splash_bg));

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#F3F6F5"));
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));

        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(100);
        bar.setVisibility(View.GONE);
        root.addView(bar, new FrameLayout.LayoutParams(-1, dp(3), Gravity.TOP));

        offline = buildOffline();
        offline.setVisibility(View.GONE);
        root.addView(offline, new FrameLayout.LayoutParams(-1, -1));

        splash = buildSplash();
        root.addView(splash, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);
        // Android 15+ (targetSdk 35/36) fòse edge-to-edge: kite espas pou barè sistèm yo ak klavye a.
        if (Build.VERSION.SDK_INT >= 35) {
            root.setOnApplyWindowInsetsListener((v, insets) -> {
                android.graphics.Insets i = insets.getInsets(
                        android.view.WindowInsets.Type.systemBars()
                        | android.view.WindowInsets.Type.displayCutout()
                        | android.view.WindowInsets.Type.ime());
                v.setPadding(i.left, i.top, i.right, i.bottom);
                return android.view.WindowInsets.CONSUMED;
            });
        }

        setupWeb();
        String start = Api.base(this) + getString(R.string.start_path);
        String open = getIntent() != null ? getIntent().getStringExtra("open_url") : null;
        if (state != null) web.restoreState(state);
        else {
            String first = resolve(open, start);
            // Lè app la louvri, kliyan ki gen aparèy konfyans lan wè paj "Bonjou, antre PIN ou" dirèkteman.
            web.loadUrl(needsLock() ? unlockUrl(first) : first);
        }
        watchNetwork();

        // Splash la disparèt apre tan minimòm lan, menm si paj la poko fin chaje (maksimòm 6 s).
        ui.postDelayed(new Runnable() { @Override public void run() { hideSplash(); } }, 6000);
        if (!Prefs.token(this).isEmpty()) { NotifyJob.schedule(this); RealtimeService.sync(this); }
    }

    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }

    /**
     * Splash screen la. Stil la soti nan admin (App Android > Aparans):
     * 0 klasik (logo + non + tèks) · 1 logo sèlman · 2 degrade · 3 kat blan · 4 imaj plen ekran.
     */
    private View buildSplash() {
        int style = getResources().getInteger(R.integer.splash_style);
        if (style == 4) {
            FrameLayout f = new FrameLayout(this);
            f.setBackgroundColor(getColor(R.color.splash_bg));
            ImageView full = new ImageView(this);
            full.setImageResource(R.drawable.splash_full);
            full.setScaleType(ImageView.ScaleType.CENTER_CROP);
            f.addView(full, new FrameLayout.LayoutParams(-1, -1));
            full.setAlpha(0f);
            full.animate().alpha(1f).setDuration(450).start();
            return f;
        }
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER);
        if (style == 2) {
            GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                    new int[]{ getColor(R.color.splash_bg), getColor(R.color.brand), getColor(R.color.notif_color) });
            l.setBackground(g);
        } else {
            l.setBackgroundColor(getColor(R.color.splash_bg));
        }
        // Pozisyon logo a (admin > App Android > Aparans): % pi wo pase mitan ekran an, ak gwosè logo a an dp
        int lift = Math.max(0, Math.min(40, getResources().getInteger(R.integer.splash_lift)));
        int size = Math.max(64, Math.min(240, getResources().getInteger(R.integer.splash_logo_dp)));
        l.setPadding(0, 0, 0, getResources().getDisplayMetrics().heightPixels * lift * 2 / 100);
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.splash_logo);
        logo.setAdjustViewBounds(true);
        View top = logo;
        if (style == 3) {
            // Logo a nan yon kat blan won ak lonbraj
            FrameLayout card = new FrameLayout(this);
            GradientDrawable cb = new GradientDrawable();
            cb.setColor(Color.WHITE);
            cb.setCornerRadius(dp(size / 4 + 8));
            card.setBackground(cb);
            card.setElevation(dp(10));
            int pad = dp(Math.max(14, size / 6));
            card.setPadding(pad, pad, pad, pad);
            card.addView(logo, new FrameLayout.LayoutParams(dp(size), dp(size)));
            top = card;
            l.addView(card, new LinearLayout.LayoutParams(-2, -2));
        } else {
            l.addView(logo, new LinearLayout.LayoutParams(dp(size), dp(size)));
        }
        if (style != 1) {
            TextView name = new TextView(this);
            name.setText(R.string.app_name);
            name.setTextColor(getColor(R.color.splash_text));
            name.setTextSize(26);
            name.setTypeface(Typeface.DEFAULT_BOLD);
            name.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
            lp.topMargin = dp(18);
            l.addView(name, lp);
            TextView tag = new TextView(this);
            tag.setText(R.string.splash_text);
            tag.setTextColor(getColor(R.color.splash_text));
            tag.setAlpha(0.75f);
            tag.setTextSize(14);
            tag.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams lp2 = new LinearLayout.LayoutParams(-2, -2);
            lp2.topMargin = dp(6);
            l.addView(tag, lp2);
        }
        top.setScaleX(0.85f); top.setScaleY(0.85f); top.setAlpha(0f);
        top.animate().scaleX(1f).scaleY(1f).alpha(1f).setDuration(600).start();
        return l;
    }

    /** Paj san koneksyon: HTML lokal (app/src/main/assets/offline.html) ak animasyon, nan lang itilizatè a. */
    private WebView buildOffline() {
        WebView w = new WebView(this);
        w.setBackgroundColor(Color.parseColor("#F3F6F5"));
        w.getSettings().setJavaScriptEnabled(true);
        w.addJavascriptInterface(new OfflineBridge(), "ZoOffline");
        w.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return true; }
        });
        return w;
    }

    private String userLang() {
        String l = Prefs.lang(this);
        if (!l.isEmpty()) return l;
        String d = Locale.getDefault().getLanguage();
        return d.equals("fr") ? "fr" : d.equals("en") ? "en" : "ht";
    }

    private String hex(int color) { return String.format("%%23%06X", 0xFFFFFF & color); }

    private void showOffline() {
        if (offline.getVisibility() == View.VISIBLE) return;
        offline.loadUrl("file:///android_asset/offline.html?lang=" + userLang() + "&brand=" + hex(getColor(R.color.brand))
                + "&accent=" + hex(getColor(R.color.notif_color)) + "&name=" + Uri.encode(getString(R.string.app_name)));
        offline.setAlpha(0f);
        offline.setVisibility(View.VISIBLE);
        offline.animate().alpha(1f).setDuration(250).start();
        hideSplash();
    }

    private void retryOnline() {
        if (offline.getVisibility() != View.VISIBLE) return;
        offline.animate().cancel();
        offline.setVisibility(View.GONE);
        String u = web.getUrl();
        if (u == null || u.startsWith("about:") || u.startsWith("data:")) web.loadUrl(Api.base(this) + getString(R.string.start_path));
        else web.reload();
    }

    /** Lè entènèt la tounen, nou rechaje paj la otomatikman. */
    private void watchNetwork() {
        if (Build.VERSION.SDK_INT < 24) return;
        try {
            ConnectivityManager cm = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);
            netCb = new ConnectivityManager.NetworkCallback() {
                @Override public void onAvailable(Network n) {
                    ui.postDelayed(new Runnable() { @Override public void run() {
                        if (offline.getVisibility() == View.VISIBLE) offline.evaluateJavascript("window.zoBack&&zoBack()", null);
                    } }, 600);
                }
            };
            cm.registerDefaultNetworkCallback(netCb);
        } catch (Exception ignored) { }
    }

    /* ---------- Verifikasyon PIN (aparèy konfyans) ---------- */
    private boolean needsLock() { return Prefs.lockSeconds(this) >= 0 && !Prefs.token(this).isEmpty(); }

    private String unlockUrl(String next) {
        String path = "/frontend/dashboard.php";
        try {
            Uri n = Uri.parse(next);
            if (n.getPath() != null && n.getPath().contains("/frontend/")) path = n.getEncodedPath() + (n.getEncodedQuery() != null ? "?" + n.getEncodedQuery() : "");
        } catch (Exception ignored) { }
        return Api.base(this) + "/frontend/unlock.php?lock=1&next=" + Uri.encode(path);
    }

    private boolean isOwnPage(String url) {
        if (url == null) return false;
        Uri u = Uri.parse(url), b = Uri.parse(Api.base(this));
        return u.getHost() != null && u.getHost().equalsIgnoreCase(b.getHost());
    }

    private void maybeLock() {
        if (!needsLock() || pausedAt == 0L) return;
        long away = (SystemClock.elapsedRealtime() - pausedAt) / 1000L;
        if (away < Math.max(5, Prefs.lockSeconds(this))) return;
        String cur = web.getUrl();
        if (!isOwnPage(cur)) return;
        if (cur.matches(".*/frontend/(unlock|login|register|forgot-pin|terms|privacy)\\.php.*")) return;
        web.loadUrl(unlockUrl(cur));
    }

    private void hideSplash() {
        if (splashDone) return;
        splashDone = true;
        splash.animate().alpha(0f).setDuration(350).withEndAction(new Runnable() {
            @Override public void run() { splash.setVisibility(View.GONE); }
        }).start();
    }

    private String resolve(String url, String fallback) {
        if (url == null || url.isEmpty()) return fallback;
        if (url.startsWith("http://") || url.startsWith("https://")) return url;
        return Api.base(this) + "/" + (url.startsWith("/") ? url.substring(1) : url);
    }

    private void setupWeb() {
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setUserAgentString(s.getUserAgentString() + " ZoCashApp/" + BuildConfigHelper.version(this));
        CookieManager cm = CookieManager.getInstance();
        cm.setAcceptCookie(true);
        cm.setAcceptThirdPartyCookies(web, true);
        web.addJavascriptInterface(new Bridge(), "ZoCashApp");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return handleUrl(req.getUrl());
            }

            @Override
            public void onPageStarted(WebView view, String url, Bitmap favicon) {
                bar.setVisibility(View.VISIBLE);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                bar.setVisibility(View.GONE);
                CookieManager.getInstance().flush();
                final long min = getResources().getInteger(R.integer.splash_ms);
                ui.postDelayed(new Runnable() { @Override public void run() { hideSplash(); } }, min);
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req.isForMainFrame()) showOffline();
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView view, int p) { bar.setProgress(p); }

            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> cb, FileChooserParams params) {
                if (fileCb != null) fileCb.onReceiveValue(null);
                fileCb = cb;
                Intent i = new Intent(Intent.ACTION_GET_CONTENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("image/*");
                try {
                    ignoreNextResume = true;
                    startActivityForResult(Intent.createChooser(i, null), REQ_FILE);
                } catch (ActivityNotFoundException e) {
                    fileCb = null;
                    return false;
                }
                return true;
            }
        });
    }

    /** true = nou jere lyen an deyò WebView la. */
    private boolean handleUrl(Uri u) {
        String scheme = u.getScheme() == null ? "" : u.getScheme().toLowerCase();
        String host = u.getHost() == null ? "" : u.getHost().toLowerCase();
        boolean external = !(scheme.equals("http") || scheme.equals("https"))
                || host.equals("wa.me") || host.endsWith("whatsapp.com") || host.equals("play.google.com")
                || host.endsWith("maps.google.com");
        if (!external) return false;
        try {
            Intent i = scheme.equals("intent") ? Intent.parseUri(u.toString(), Intent.URI_INTENT_SCHEME) : new Intent(Intent.ACTION_VIEW, u);
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
        } catch (Exception ignored) { }
        return true;
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (req == REQ_FILE && fileCb != null) {
            Uri[] result = null;
            if (res == RESULT_OK && data != null && data.getData() != null) result = new Uri[]{data.getData()};
            fileCb.onReceiveValue(result);
            fileCb = null;
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        String open = intent.getStringExtra("open_url");
        if (open != null && !open.isEmpty()) web.loadUrl(resolve(open, Api.base(this)));
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
        if (ignoreNextResume) ignoreNextResume = false; else maybeLock();
        pausedAt = 0L;
        // Lè app la louvri, nou tcheke notifikasyon yo tousuit.
        new Thread(new Runnable() { @Override public void run() { Api.poll(getApplicationContext()); } }).start();
        RealtimeService.sync(this);
    }

    @Override
    protected void onPause() {
        pausedAt = SystemClock.elapsedRealtime();
        RealtimeService.stop();
        web.onPause();
        CookieManager.getInstance().flush();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        try {
            if (netCb != null && Build.VERSION.SDK_INT >= 24) ((ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE)).unregisterNetworkCallback(netCb);
        } catch (Exception ignored) { }
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        if (offline.getVisibility() == View.VISIBLE) { finish(); return; }
        web.evaluateJavascript("(function(){var s=document.querySelector('.sheet.on');if(s){window.closeSheets&&closeSheets();return 'closed'}return ''})()", new ValueCallback<String>() {
            @Override public void onReceiveValue(String v) {
                if (v != null && v.contains("closed")) return;
                if (web.canGoBack()) web.goBack(); else finish();
            }
        });
    }

    private void askNotifPermission() {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            ignoreNextResume = true;
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_NOTIF);
        }
    }

    /** Bouton "Eseye ankò" paj san koneksyon an. */
    private class OfflineBridge {
        @JavascriptInterface
        public void retry() { ui.post(new Runnable() { @Override public void run() { retryOnline(); } }); }
    }

    /** Fonksyon sit la ka rele: window.ZoCashApp.setToken(...) */
    private class Bridge {
        @JavascriptInterface
        public void setToken(final String token) {
            if (token == null || token.length() < 20) return;
            if (token.equals(Prefs.token(MainActivity.this))) return;
            Prefs.setToken(MainActivity.this, token);
            ui.post(new Runnable() {
                @Override public void run() {
                    askNotifPermission();
                    NotifyJob.schedule(MainActivity.this);
                    new Thread(new Runnable() { @Override public void run() { Api.poll(getApplicationContext()); RealtimeService.sync(getApplicationContext()); } }).start();
                }
            });
        }

        @JavascriptInterface
        public void clearToken() {
            Prefs.setToken(MainActivity.this, "");
            ui.post(new Runnable() {
                @Override public void run() {
                    NotifyJob.cancel(MainActivity.this);
                    RealtimeService.sync(MainActivity.this);
                }
            });
        }

        @JavascriptInterface
        public void setLang(String l) { Prefs.setLang(MainActivity.this, l); }

        @JavascriptInterface
        public void setLock(int seconds) { Prefs.setLockSeconds(MainActivity.this, seconds); }

        @JavascriptInterface
        public String hasToken() { return Prefs.token(MainActivity.this).isEmpty() ? "0" : "1"; }

        @JavascriptInterface
        public String version() { return BuildConfigHelper.version(MainActivity.this); }

        @JavascriptInterface
        public void requestNotifications() { ui.post(new Runnable() { @Override public void run() { askNotifPermission(); } }); }

        /** Louvri yon lyen deyò app la (navigatè telefòn nan), egz. verifikasyon idantite kat la ki bezwen kamera. */
        @JavascriptInterface
        public void openExternal(final String url) {
            ui.post(new Runnable() { @Override public void run() {
                try {
                    Uri u = Uri.parse(url);
                    String sc = u.getScheme() == null ? "" : u.getScheme().toLowerCase();
                    if (!sc.equals("https")) return;
                    Intent i = new Intent(Intent.ACTION_VIEW, u);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) { }
            } });
        }
    }
}
