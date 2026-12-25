package org.goobi.uitest;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
public class PanelProbe extends Instrumentation {
    private static final String QA="com.grooxyxy.goobi.studio.qa";
    private Activity a;
    private volatile String snapshot;
    private volatile boolean backgrounded;
    private volatile boolean hasReturned;
    @Override public void callActivityOnStop(Activity target){
        super.callActivityOnStop(target);
        if (target==a) { backgrounded=true; Bundle m=new Bundle();m.putString("PHASE","STOPPED");sendStatus(1,m); }
    }
    @Override public void callActivityOnResume(Activity target){
        super.callActivityOnResume(target);
        if(target==a&&backgrounded){hasReturned=true;Bundle m=new Bundle();m.putString("PHASE","RESUMED");sendStatus(1,m);}
    }
    @Override public void onCreate(Bundle b){ super.onCreate(b); start(); }
    private void inspect(View v,JSONArray arr) throws Exception {
        if (!v.isShown())return;
        if (v instanceof TextView && (v.isClickable()||v.getContentDescription()!=null)){
            int[] p=new int[2];v.getLocationOnScreen(p);
            String bounds="["+p[0]+","+p[1]+"]["+(p[0]+v.getWidth())+","+(p[1]+v.getHeight())+"]";
            arr.put(new JSONObject().put("content-desc",String.valueOf(v.getContentDescription())).put("text",((TextView)v).getText().toString()).put("bounds",bounds).put("enabled",String.valueOf(v.isEnabled())).put("class",v.getClass().getName()));
        }
        if(v instanceof ViewGroup){ ViewGroup g=(ViewGroup)v; for(int i=0;i<g.getChildCount();++i)inspect(g.getChildAt(i),arr); }
    }
    private void capture(){try{JSONArray x=new JSONArray(); inspect(a.getWindow().getDecorView(),x);snapshot=x.toString();}catch(Exception e){snapshot="[]";}}
    @Override public void onStart(){
        if(!QA.equals(getTargetContext().getPackageName())){finish(0,new Bundle());return;}
        a=startActivitySync(new Intent(Intent.ACTION_MAIN).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).setClassName(QA,"com.whisk3d.Whisk3DActivity"));
        String prev="";
        for(int i=0;i<1500 && !a.isFinishing();i++){
            runOnMainSync(this::capture);
            if(!snapshot.equals(prev)){
                prev=snapshot; Bundle out=new Bundle();out.putString("GOOBI_QA_NODES",snapshot);sendStatus(1,out);
            }
            if(hasReturned && snapshot.contains("MCP · Offline") && !snapshot.contains("Salin ID publik Goobi:"))break;
            SystemClock.sleep(320);
        }
        finish(Activity.RESULT_OK,new Bundle());
    }
}