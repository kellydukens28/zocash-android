# ZoCash — règ R8/ProGuard
# Pon JavaScript yo (WebView): non metòd yo dwe rete egzak, sinon window.ZoCashApp.* pa mache.
-keepattributes JavascriptInterface,*Annotation*
-keepclassmembers class * {
    @android.webkit.JavascriptInterface <methods>;
}
-keep class net.zocash.app.MainActivity$Bridge { *; }
-keep class net.zocash.app.MainActivity$OfflineBridge { *; }
# Kenbe nimewo liy yo nan rapò kraze yo (mapping.txt la fè rès la)
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
