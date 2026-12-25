package com.whisk3d;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;

/** Keeps an explicitly requested, in-memory editor session alive. All entry points
 * here are on the main looper. No exported service, boot receiver or persisted grants. */
public final class GoobiService extends Service {
    private static final String CHANNEL="goobi.mcp", STOP="com.whisk3d.MCP_STOP";
    private static final int ID=2241;
    private static GoobiBridge owner;
    private static GoobiService instance;
    private GoobiBridge attached;
    private String shown;

    static boolean start(Context app, GoobiBridge bridge){
        if(owner!=null && owner!=bridge)return false;
        owner=bridge;
        Intent start=new Intent(app,GoobiService.class);
        try {
            if(Build.VERSION.SDK_INT>=26)app.startForegroundService(start);
            else app.startService(start);
            return true;
        } catch(RuntimeException denied){owner=null;return false;}
    }
    static void sync(GoobiBridge b){
        if(owner!=b)return;
        if(!b.busy()){
            owner=null;
            if(instance!=null)instance.finishSession();
        }else if(instance!=null && instance.attached==b){
            instance.refresh(b.status());
        }
    }
    private Notification notification(String status){
        Notification.Builder n;
        if(Build.VERSION.SDK_INT>=26){
            NotificationManager nm=(NotificationManager)getSystemService(NOTIFICATION_SERVICE);
            NotificationChannel channel=new NotificationChannel(CHANNEL,"Koneksi MCP",NotificationManager.IMPORTANCE_LOW);
            channel.setShowBadge(false);nm.createNotificationChannel(channel);
            n=new Notification.Builder(this,CHANNEL);
        } else n=new Notification.Builder(this).setPriority(Notification.PRIORITY_LOW);
        int flags=PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT>=23?PendingIntent.FLAG_IMMUTABLE:0);
        Intent open=new Intent(this,Whisk3DActivity.class).setAction(Intent.ACTION_MAIN)
                .addCategory(Intent.CATEGORY_LAUNCHER).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_ACTIVITY_NEW_TASK);
        Intent stop=new Intent(this,GoobiService.class).setAction(STOP);
        return n.setSmallIcon(R.drawable.ic_goobi_session).setContentTitle("Goobi · MCP")
                .setContentText(status).setShowWhen(false).setOngoing(true).setOnlyAlertOnce(true)
                .setCategory(Notification.CATEGORY_SERVICE).setVisibility(Notification.VISIBILITY_PRIVATE)
                .setContentIntent(PendingIntent.getActivity(this,0,open,flags))
                .addAction(android.R.drawable.ic_menu_close_clear_cancel,"Putuskan",PendingIntent.getService(this,1,stop,flags)).build();
    }
    private void refresh(String status){
        if(status.equals(shown))return;
        try{
            Notification n=notification(status);
            if(Build.VERSION.SDK_INT>=34)startForeground(ID,n,ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
            else startForeground(ID,n);
            shown=status;
        }catch(RuntimeException denied){
            if(attached!=null)attached.serviceUnavailable();
            finishSession();
        }
    }
    @Override public int onStartCommand(Intent intent,int flags,int startId){
        instance=this;
        if(intent==null || STOP.equals(intent.getAction())){
            stopFromUser();return START_NOT_STICKY;
        }
        attached=owner;
        refresh(attached!=null?attached.status():"Menutup sesi");
        if(attached!=null && attached.busy())attached.startSocket();
        else finishSession();
        return START_NOT_STICKY;
    }
    private void finishSession(){
        if(owner==attached)owner=null;
        attached=null;shown=null;
        if(instance==this)instance=null;
        stopForeground(true);stopSelf();
    }
    private void stopFromUser(){
        GoobiBridge b=owner;
        if(b!=null)b.disconnect();
        finishSession();
    }
    @Override public void onTaskRemoved(Intent rootIntent){stopFromUser();super.onTaskRemoved(rootIntent);}
    @Override public void onDestroy(){
        if(instance==this){
            instance=null;
            if(attached!=null && owner==attached){owner=null;attached.disconnect();}
        }
        attached=null;super.onDestroy();
    }
    @Override public IBinder onBind(Intent intent){return null;}
}
