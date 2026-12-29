package com.paperleaf.widget;

import androidx.annotation.NonNull;
import io.flutter.embedding.engine.plugins.FlutterPlugin;

/**
 * Minimal FlutterPlugin entry class required so Flutter registers this local Android
 * plugin during build. No MethodChannel or background service is needed because the
 * Quick Write widget launches Paperleaf using standard Android deep-link Intents
 * (`paperleaf://quickwrite/quickwrite`), handled natively by Flet's router.
 */
public class PaperleafQuickWriteWidgetPlugin implements FlutterPlugin {
    @Override
    public void onAttachedToEngine(@NonNull FlutterPluginBinding flutterPluginBinding) {
        // Nothing to register — widget operates purely through Android AppWidgetProvider + deep links.
    }

    @Override
    public void onDetachedFromEngine(@NonNull FlutterPluginBinding binding) {
        // Nothing to clean up.
    }
}
