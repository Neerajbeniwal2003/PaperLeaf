package com.paperleaf.widget;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.widget.RemoteViews;

/**
 * Native Android home-screen AppWidget for "Paperleaf Quick Write".
 *
 * HOW IT WORKS:
 * 1. Android calls `onUpdate()` when the widget is placed on the home screen (or after reboot).
 * 2. We inflate `R.layout.paperleaf_quick_write_widget` into a `RemoteViews` object,
 *    which Android's home-screen launcher renders safely in its own process.
 * 3. We attach an immutable `PendingIntent` to the entire widget container (`quick_write_root`).
 * 4. When tapped, Android fires `Intent.ACTION_VIEW` with `paperleaf://quickwrite/quickwrite`
 *    directly at Paperleaf's existing `MainActivity` (`FLAG_ACTIVITY_SINGLE_TOP` prevents
 *    creating duplicate app instances).
 * 5. Flet's built-in deep-linking bootstrap delivers route `/quickwrite` to Python's
 *    `AppRouter`, which opens a fresh blank entry inside the existing `EditorView`.
 */
public class QuickWriteWidgetProvider extends AppWidgetProvider {

    // Deep-link URI matching `[tool.flet.android.deep_linking]` in `pyproject.toml`.
    // Scheme = "paperleaf", Host = "quickwrite", Path = "/quickwrite".
    private static final String QUICK_WRITE_URI = "paperleaf://quickwrite/quickwrite";

    @Override
    public void onUpdate(
            Context context,
            AppWidgetManager appWidgetManager,
            int[] appWidgetIds
    ) {
        // Update every instance of the Quick Write widget placed on the user's home screen.
        for (int appWidgetId : appWidgetIds) {
            updateWidget(context, appWidgetManager, appWidgetId);
        }
    }

    private static void updateWidget(
            Context context,
            AppWidgetManager appWidgetManager,
            int appWidgetId
    ) {
        // `RemoteViews` represents a lightweight UI hierarchy sent to the Android launcher.
        RemoteViews views = new RemoteViews(
                context.getPackageName(),
                R.layout.paperleaf_quick_write_widget
        );

        // Build an explicit deep-link Intent targeting only Paperleaf's own package.
        Intent launchIntent = new Intent(Intent.ACTION_VIEW, Uri.parse(QUICK_WRITE_URI));
        launchIntent.setPackage(context.getPackageName());
        // Reuse the existing MainActivity task cleanly instead of stacking duplicate instances.
        launchIntent.addFlags(
                Intent.FLAG_ACTIVITY_NEW_TASK
                        | Intent.FLAG_ACTIVITY_SINGLE_TOP
                        | Intent.FLAG_ACTIVITY_CLEAR_TOP
        );

        // `PendingIntent.FLAG_IMMUTABLE` is required on Android 12+ (API 31+) for security.
        // `FLAG_UPDATE_CURRENT` keeps the intent fresh if the widget is updated later.
        PendingIntent pendingIntent = PendingIntent.getActivity(
                context,
                appWidgetId,
                launchIntent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        // Make the entire emerald widget card a generous, easy-to-tap target.
        views.setOnClickPendingIntent(R.id.quick_write_root, pendingIntent);

        // Hand the finalized RemoteViews back to Android's AppWidgetManager.
        appWidgetManager.updateAppWidget(appWidgetId, views);
    }
}
