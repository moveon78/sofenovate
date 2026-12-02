package org.study.course;

import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.os.Build;
import android.util.DisplayMetrics;
import android.view.MotionEvent;
import android.view.View;
import com.oplus.forecast.MotionPredictor;
import com.oplus.forecast.TouchPointInfo;
import java.util.Locale;

final class InkView extends View {
    private final Paint ink = new Paint(Paint.ANTI_ALIAS_FLAG);
    private Bitmap page;
    private Canvas paper;
    private float x, y;
    private TouchPointInfo preview;
    private MotionPredictor engine;
    private boolean predictionUnavailable;
    private int pointer = -1;
    boolean marked;

    InkView(Context context) {
        super(context);
        setContentDescription("手写页");
        ink.setColor(Color.rgb(28, 42, 33));
        ink.setStrokeCap(Paint.Cap.ROUND);
        setBackgroundColor(Color.WHITE);
    }

    private void enablePrediction() {
        String maker = Build.MANUFACTURER.toLowerCase(Locale.ROOT);
        if (engine != null || predictionUnavailable || !(maker.equals("oppo") || maker.equals("oneplus"))) return;
        try {
            var meta = getContext().getPackageManager().getApplicationInfo(
                getContext().getPackageName(), PackageManager.GET_META_DATA).metaData;
            if (meta == null || meta.getString("com.oplus.ocs.ipepencil.AUTH_CODE", "").isEmpty()) return;
            engine = new MotionPredictor();
            DisplayMetrics dm = getResources().getDisplayMetrics();
            engine.setMaxPredictTime(16f);
            engine.setRefreshRate(getDisplay().getRefreshRate());
            engine.setDpi(dm.xdpi, dm.ydpi);
        } catch (Exception | LinkageError unavailable) { disablePrediction(); }
    }

    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        if (w <= 0 || h <= 0) return;
        Bitmap prior = page;
        page = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        paper = new Canvas(page);
        paper.drawColor(Color.WHITE);
        if (prior != null) paper.drawBitmap(prior, null, new Rect(0,0,w,h), null);
    }

    Bitmap original() { return page; }
    void clear() { if (paper != null) paper.drawColor(Color.WHITE); marked=false; preview=null; invalidate(); }

    @Override protected void onDraw(Canvas canvas) {
        if (page != null) canvas.drawBitmap(page, 0, 0, null);
        if (preview != null) canvas.drawLine(x, y, preview.getX(), preview.getY(), ink);
    }

    private void sample(float px, float py, float pressure, float tilt, long time, boolean predict) {
        ink.setStrokeWidth(Math.max(2f, Math.min(8f, pressure * 6f)));
        paper.drawLine(x,y,px,py,ink);
        x=px; y=py;
        if (predict && engine != null) {
            try { engine.pushTouchPoint(new TouchPointInfo(px,py,pressure,tilt,time)); }
            catch (RuntimeException | LinkageError e) { disablePrediction(); }
        }
    }

    @Override public boolean onTouchEvent(MotionEvent e) {
        if (paper == null) return false;
        int action=e.getActionMasked();
        if (action==MotionEvent.ACTION_CANCEL) { pointer=-1; preview=null; invalidate(); return true; }
        if (action==MotionEvent.ACTION_DOWN) {
            pointer=e.getPointerId(0); x=e.getX(); y=e.getY(); marked=true;
            if (e.getToolType(0)==MotionEvent.TOOL_TYPE_STYLUS) enablePrediction();
            if (engine != null && e.getToolType(0) == MotionEvent.TOOL_TYPE_STYLUS) {
                try {
                    engine.reset();
                    engine.pushTouchPoint(new TouchPointInfo(x, y, e.getPressure(), e.getAxisValue(MotionEvent.AXIS_TILT), e.getEventTime()));
                } catch (RuntimeException | LinkageError unavailable) { disablePrediction(); }
            }
            ink.setStrokeWidth(3); paper.drawPoint(x,y,ink); preview=null;
        } else if (pointer>=0) {
            int i=e.findPointerIndex(pointer);
            if(i<0)return true;
            boolean pen=e.getToolType(i)==MotionEvent.TOOL_TYPE_STYLUS;
            for(int j=0;j<e.getHistorySize();j++)
                sample(e.getHistoricalX(i,j),e.getHistoricalY(i,j),e.getHistoricalPressure(i,j),
                       e.getHistoricalAxisValue(MotionEvent.AXIS_TILT,i,j),e.getHistoricalEventTime(j),pen);
            sample(e.getX(i),e.getY(i),e.getPressure(i),e.getAxisValue(MotionEvent.AXIS_TILT,i),e.getEventTime(),pen);
            preview = null;
            if (pen && engine != null && action == MotionEvent.ACTION_MOVE) {
                try { preview = engine.predictTouchPoint(); }
                catch (RuntimeException | LinkageError unavailable) { disablePrediction(); }
            }
            if(action==MotionEvent.ACTION_UP || (action==MotionEvent.ACTION_POINTER_UP && e.getActionIndex()==i))pointer=-1;
        }
        invalidate(); return true;
    }

    private void disablePrediction() {
        predictionUnavailable = true;
        release();
    }

    private void release() {
        MotionPredictor previous = engine;
        engine = null;
        preview = null;
        if (previous != null) {
            try { previous.destroy(); }
            catch (RuntimeException | LinkageError unavailable) { predictionUnavailable = true; }
        }
    }
    @Override protected void onDetachedFromWindow(){release();super.onDetachedFromWindow();}
}
