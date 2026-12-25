package com.whisk3d;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.WebSocket;
import okhttp3.WebSocketListener;
import org.json.JSONObject;

final class GoobiBridge {
    interface Observer { void refresh(); void approved(String code); }
    private String pendingCode;
    private static final AtomicLong seq=new AtomicLong();
    private static final OkHttpClient client=new OkHttpClient.Builder()
            .followRedirects(false).followSslRedirects(false).retryOnConnectionFailure(false)
            .connectTimeout(12,TimeUnit.SECONDS).pingInterval(20,TimeUnit.SECONDS).build();
    private final Handler ui=new Handler(Looper.getMainLooper());
    private final Observer observer;
    private final Context app;
    private boolean requested;
    private volatile int retryCount;
    private final Runnable retry=this::startSocket;
    private static native void nativeSession(boolean active);
    private final String key;
    final String fingerprint;
    private WebSocket socket;
    private long generation;
    private boolean canEdit;
    private String message="Belum terhubung";
    private static native void nativeGrant(long generation,boolean edit);
    private GoobiTransfer transfer;
    private static native byte[] nativeAsset(long generation,long sceneId,long revision,float[] position,byte[] payload,String image);
    private static native byte[] nativeRun(long generation,int op,long sceneId,long objectId,int shape,int mask,float[] values);

    private static String hex(byte[] bytes) {
        char[] chars="0123456789abcdef".toCharArray();
        StringBuilder b=new StringBuilder(bytes.length*2);
        for(byte x:bytes)b.append(chars[(x&255)>>>4]).append(chars[x&15]);
        return b.toString();
    }
    GoobiBridge(Context context,Observer observer) throws Exception {
        this.observer=observer; app=context.getApplicationContext();
        SharedPreferences data=context.getSharedPreferences("goobi_device",Context.MODE_PRIVATE);
        String k=data.getString("credential",null);
        if(k==null || !k.matches("[a-f0-9]{64}")){
            byte[] bytes=new byte[32];new SecureRandom().nextBytes(bytes);k=hex(bytes);
            if(!data.edit().putString("credential",k).commit())throw new java.io.IOException();
        }
        key=k;
        fingerprint=hex(MessageDigest.getInstance("SHA-256").digest(k.getBytes(StandardCharsets.US_ASCII)));
    }
    synchronized boolean busy(){return requested;}
    synchronized boolean connected(){return generation!=0;}
    synchronized boolean editing(){return canEdit;}
    synchronized String status(){return message;}
    private void notifyUi(){ui.post(()->{GoobiService.sync(this);observer.refresh();});}
    private void grant(boolean edit){
        transfer=null;generation=seq.incrementAndGet();canEdit=edit;nativeGrant(generation,edit);
        message=edit?"Izin edit aktif":"Terhubung · hanya baca";notifyUi();
    }
    synchronized void edit(boolean edit){if(connected() && canEdit!=edit)grant(edit);}
    synchronized void disconnect(){stop("Koneksi dimatikan");}
    synchronized void serviceUnavailable(){stop("Gagal memulai layanan MCP");}
    private void revoke(){
        transfer=null;pendingCode=null;WebSocket w=socket; socket=null; generation=0; canEdit=false;
        nativeGrant(0,false);
        if(w!=null)w.cancel();
    }
    private void stop(String reason){
        if(!requested)return;
        requested=false;ui.removeCallbacks(retry);
        revoke();nativeSession(false);message=reason;
        if(Looper.myLooper()==Looper.getMainLooper())GoobiService.sync(this);
        notifyUi();
    }
    private synchronized void end(WebSocket w,String reason){
        if(w!=null && w==socket)stop(reason);
    }
    private synchronized void lost(WebSocket w){
        if(w!=socket||!requested)return;
        revoke(); // a new WebSocket always starts read-only, never replay commands
        int seconds=Math.min(30,1<<Math.min(retryCount,5));
        if(retryCount<6)retryCount++;
        message="Sambung ulang dalam "+seconds+" dtk · hanya baca";
        ui.removeCallbacks(retry);ui.postDelayed(retry,seconds*1000L);notifyUi();
    }
    synchronized void connect(){
        if(requested)return;
        requested=true;retryCount=0;nativeSession(true);
        message="Menghubungkan…";
        if(!GoobiService.start(app,this)){serviceUnavailable();return;}
        notifyUi();
    }
    synchronized void startSocket(){
        if(!requested || socket!=null)return;
        message="Menghubungkan…";notifyUi();
        Request req=new Request.Builder().url(BuildConfig.GOOBI_WS).header("Authorization","Bearer "+key).build();
        socket=client.newWebSocket(req,new WebSocketListener(){
            @Override public void onOpen(WebSocket w,Response response){
                synchronized(GoobiBridge.this){if(socket==w&&requested){retryCount=0;grant(false);}else w.cancel();}
            }
            @Override public void onMessage(WebSocket w,String raw){receive(w,raw);}
            @Override public void onClosing(WebSocket w,int code,String reason){
                if(code==1001 || code==1011 || code==1012 || code==1013)lost(w);
                else end(w,"Koneksi ditutup");
            }
            @Override public void onClosed(WebSocket w,int code,String reason){end(w,"Koneksi ditutup");}
            @Override public void onFailure(WebSocket w,Throwable error,Response r){
                int code=r==null?0:r.code();
                if(error instanceof javax.net.ssl.SSLHandshakeException || error instanceof javax.net.ssl.SSLPeerUnverifiedException){
                    end(w,"Koneksi aman gagal");return;
                }
                if(code==0 || code==408 || code==429 || code>=500 || (code==409 && retryCount>0)){lost(w);return;}
                end(w,code==401?"ID HP belum dipasangkan":code==409?"Sesi lain masih aktif":
                    code==404?"Bridge belum dipasang di Worker":"Koneksi ditolak · coba lagi");
            }
        });
    }
    // Only the authenticated phone can mint a single-use sign-in code. The bridge
    // stores its digest on this socket for 180 seconds. Never send it as a tool result.
    synchronized boolean access(boolean revoke){
        if(!connected() || socket==null)return false;
        try{
            JSONObject packet=new JSONObject();pendingCode=null;
            if(revoke)packet.put("revoke",true);
            else {
                byte[] r=new byte[8];new SecureRandom().nextBytes(r);pendingCode=hex(r);
                packet.put("login",hex(MessageDigest.getInstance("SHA-256").digest(pendingCode.getBytes(StandardCharsets.US_ASCII))));
            }
            return socket.send(packet.toString());
        }catch(Exception e){pendingCode=null;return false;}
    }
    private static JSONObject parseReply(byte[] bytes) throws Exception {
        if(bytes==null)throw new IllegalArgumentException();
        return new JSONObject(new String(bytes,StandardCharsets.UTF_8));
    }
    private static JSONObject failure(String error) throws Exception {return new JSONObject().put("error",error);}
    private JSONObject execute(GoobiCommand c,long gen) throws Exception {
        if(c.op<8)return parseReply(nativeRun(gen,c.op,c.sceneId,c.objectId,c.shape,c.mask,c.values));
        long now=android.os.SystemClock.elapsedRealtime();
        if(c.op==8){
            JSONObject check=parseReply(nativeRun(gen,c.op,c.sceneId,0,0,0,c.values));if(check.has("error"))return check;
            synchronized(this){
                if(gen!=generation||!canEdit)return failure("REVOKED");
                if(transfer!=null&&now<transfer.expires)return failure("TRANSFER_BUSY");
                transfer=new GoobiTransfer(c,gen,check.getLong("revision"),now);
                final String expireId=transfer.id;
                ui.postDelayed(()->{synchronized(GoobiBridge.this){if(transfer!=null&&transfer.id.equals(expireId))transfer=null;}},300000);
                return new JSONObject().put("transfer",transfer.id).put("offset",0).put("maxChunk",196608).put("ttlSeconds",300);
            }
        }
        GoobiTransfer current;
        synchronized(this){
            current=transfer;
            if(!canEdit||current==null||!current.matches(c,gen,now))return failure("STALE_TRANSFER");
            if(c.op==11){transfer=null;return new JSONObject().put("cancelled",true);}
            if(c.op==10){
                if(c.offset!=current.offset)return failure("INVALID_OFFSET");
                byte[] bytes=android.util.Base64.decode(c.data,android.util.Base64.NO_WRAP);
                current.write(c.offset,bytes);return new JSONObject().put("offset",current.offset);
            }
            if(c.op!=9||current.offset!=current.bytes.length)return failure("INCOMPLETE_TRANSFER");
            transfer=null; // commit consumes the handle, never replay on reconnect
        }
        if(!current.valid())return failure("CHECKSUM_MISMATCH");
        java.io.File png;
        try{png=GoobiPaint.prepare(app,current);}catch(Exception e){return failure("INVALID_ASSET_OR_PNG");}
        JSONObject result=parseReply(nativeAsset(gen,current.scene,current.revision,current.position,current.bytes,png==null?"":png.getAbsolutePath()));
        if(result.has("error")){
            if(png!=null&&!result.optString("error").equals("EDITOR_ERROR"))png.delete();
        }else result.put("sha256",current.digest);
        return result;
    }
    private void receive(WebSocket w,String raw){
        if(raw.length()>270336){end(w,"Pesan terlalu besar");return;}
        try{
            JSONObject req=new JSONObject(raw);
            if(req.has("auth")){
                synchronized(this){
                    if(w!=socket || generation==0)return;
                    boolean revoked="revoked".equals(req.optString("auth"));
                    if(!revoked && (!"ready".equals(req.optString("auth")) || pendingCode==null))return;
                    final String code=revoked?null:pendingCode;pendingCode=null;
                    ui.post(()->{synchronized(GoobiBridge.this){if(socket==w)observer.approved(code);}});
                }return;
            }
            String id=req.getString("id");
            if(!id.matches("[0-9a-f-]{36}"))throw new IllegalArgumentException();
            long gen; boolean editing;
            synchronized(this){if(socket!=w || generation==0)return;gen=generation;editing=canEdit;}
            JSONObject reply=new JSONObject().put("id",id);
            try {
                GoobiCommand c=GoobiCommand.parse(req.getString("name"),req.getJSONObject("args"));
                if(c.write() && !editing){reply.put("ok",false).put("error","READ_ONLY: enable edits on the phone first");}
                else {
                    JSONObject out=execute(c,gen);
                    if(out.has("error"))reply.put("ok",false).put("error",out.getString("error"));
                    else reply.put("ok",true).put("value",out.put("canEdit",editing));
                }
            } catch(Exception e){reply.put("ok",false).put("error","INVALID_REQUEST");}
            synchronized(this){
                if(socket!=w)return;
                if(generation!=gen)reply=new JSONObject().put("id",id).put("ok",false).put("error","PERMISSION_CHANGED: check scene");
                w.send(reply.toString());
            }
        } catch(Exception e){end(w,"Pesan tidak dikenali");}
    }
}