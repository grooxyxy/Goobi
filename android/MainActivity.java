package id.goobi.raut;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.*;
import android.widget.FrameLayout;
import android.widget.Toast;
import java.io.*;
import java.util.Base64;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;

/** WebView only renders the single packaged editor; no external navigation. */
public final class MainActivity extends Activity {
    private static final String PAGE="https://appassets.androidplatform.net/Raut3D.html";
    private static final int CREATE=10, OPEN=11;
    private static final String STATE_PENDING_EXPORT="pending_export";
    private final Host host=new Host();
    private WebView web;
    private volatile boolean visible;
    private String pendingExportHandle;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        pendingExportHandle=state==null?null:state.getString(STATE_PENDING_EXPORT);
        if(!PendingExport.isSafeHandle(pendingExportHandle)||!new File(getFilesDir(),pendingExportHandle).isFile())pendingExportHandle=null;
        FrameLayout frame=new FrameLayout(this);
        frame.setBackgroundColor(0xff15191f);
        if(android.os.Build.VERSION.SDK_INT>=35){
            frame.setOnApplyWindowInsetsListener((v, insets)->{
                android.graphics.Insets b=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
                v.setPadding(b.left,b.top,b.right,b.bottom);return WindowInsets.CONSUMED;
            });
        }
        setContentView(frame);
        startEditor(frame);
    }
    private void startEditor(FrameLayout frame){
        if(isFinishing() || isDestroyed() || web!=null)return;
        try { web=new WebView(this); }
        catch(RuntimeException e){ recoveryScreen(frame,"Android System WebView tidak tersedia. Perbarui WebView lalu coba lagi.");return; }
        frame.addView(web,new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        web.setBackgroundColor(0xff15191f);
        WebSettings settings=web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean onRenderProcessGone(WebView lost,RenderProcessGoneDetail detail){
                if(lost!=web)return true;
                host.stop();host.jsReady=false;
                frame.removeView(lost);web=null;lost.destroy();
                recoveryScreen(frame,detail.didCrash()?"Tampilan 3D terhenti.":"Android menghentikan tampilan untuk menghemat memori.");
                return true;
            }
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){return true;}
            @Override public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest r){
                if(r.isForMainFrame()&&PAGE.equals(r.getUrl().toString())){
                    try{return new WebResourceResponse("text/html","UTF-8",getAssets().open("Raut3D.html"));}
                    catch(IOException e){notice("Editor tidak ditemukan");}
                }
                return new WebResourceResponse("text/plain","UTF-8",403,"Forbidden",null,new ByteArrayInputStream(new byte[0]));
            }
        });
        web.addJavascriptInterface(host,"Host");
        web.loadUrl(PAGE);
    }
    // Explicit retry avoids a crash loop on devices with a persistently failing renderer.
    private void recoveryScreen(FrameLayout frame,String message){
        if(isFinishing()||isDestroyed())return;
        android.widget.Button retry=new android.widget.Button(this);
        retry.setText(message+"\n\nKetuk untuk membuka kembali proyek terakhir yang tersimpan.");
        retry.setAllCaps(false);
        retry.setOnClickListener(v->{frame.removeView(retry);startEditor(frame);});
        FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,ViewGroup.LayoutParams.WRAP_CONTENT,android.view.Gravity.CENTER);
        frame.addView(retry,lp);
    }
    @Override protected void onSaveInstanceState(Bundle state) {
        if(PendingExport.isSafeHandle(pendingExportHandle))state.putString(STATE_PENDING_EXPORT,pendingExportHandle);
        super.onSaveInstanceState(state);
    }
    private void deletePendingExport(String handle){
        if(!PendingExport.isSafeHandle(handle))return;
        try{PendingExport.delete(getFilesDir(),handle);}catch(IOException e){notice("Ekspor sementara tidak dapat dibersihkan");}
    }
    private void notice(String s){runOnUiThread(()->Toast.makeText(getApplicationContext(),s,Toast.LENGTH_LONG).show());}
    @Override protected void onStart(){super.onStart();visible=true;}
    @Override protected void onStop(){
        visible=false;host.stop();
        if(web!=null)web.evaluateJavascript("window.rautStopped && window.rautStopped()",null);
        super.onStop();
    }
    @Override public void onBackPressed(){
        if(web==null){finish();return;}
        web.evaluateJavascript("window.rautClose && window.rautClose()",r->{if(!"true".equals(r))finish();});
    }
    @Override protected void onDestroy(){
        visible=false;host.stop();
        if(web!=null){
            if(web.getParent() instanceof ViewGroup)((ViewGroup)web.getParent()).removeView(web);
            web.removeJavascriptInterface("Host");web.destroy();web=null;
        }
        super.onDestroy();
    }
    public final class Host {
        private volatile Loop server;
        private volatile long generation;
        private boolean jsReady;
        private String queuedImport;
        @JavascriptInterface public void ready(){
            runOnUiThread(()->{if(web!=null){jsReady=true;deliverImport();}});
        }
        private void queueImport(String encoded){
            runOnUiThread(()->{queuedImport=encoded;deliverImport();});
        }
        private void deliverImport(){
            if(web==null||!jsReady||queuedImport==null||isDestroyed())return;
            web.evaluateJavascript("window.rautImport('"+queuedImport+"')",null);
            queuedImport=null;
        }
        @JavascriptInterface public synchronized String start(){
            if(!visible)return "";
            if(server!=null)return server.secret;
            final long gen=++generation;
            try{server=new Loop(b64->dispatch(gen,b64));return server.secret;}
            catch(Exception e){return "";}
        }
        @JavascriptInterface public synchronized void stop(){
            generation++;
            if(server!=null){server.close();server=null;}
        }
        private String dispatch(long gen,String b64)throws Exception {
            CountDownLatch latch=new CountDownLatch(1);
            AtomicReference<String> out=new AtomicReference<>();
            long deadline=android.os.SystemClock.elapsedRealtime()+14000;
            runOnUiThread(()->{
                if(web==null || !visible || server==null || generation!=gen || android.os.SystemClock.elapsedRealtime()>deadline){latch.countDown();return;}
                // Base64 only: the JSON request is never executed as script.
                web.evaluateJavascript("window.rautRpc('"+b64+"')",r->{out.set(r);latch.countDown();});
            });
            if(!latch.await(15,TimeUnit.SECONDS)||out.get()==null)throw new IOException("No response");
            return out.get();
        }
        @JavascriptInterface public void save(String name,String data){
            if(!visible||name==null||!name.matches("[a-zA-Z0-9_ -]{1,48}\\.(glb|obj|stl|raut)")||data==null||data.length()>22000000){notice("Berkas tidak valid");return;}
            // Decode and persist on WebView's bridge thread, before launching the picker.
            final String handle;
            try{handle=PendingExport.persist(getFilesDir(),Base64.getDecoder().decode(data));}
            catch(Exception e){notice("Gagal menyiapkan ekspor");return;}
            runOnUiThread(()->{
                if(!visible||isDestroyed()||pendingExportHandle!=null){
                    deletePendingExport(handle);
                    if(pendingExportHandle!=null)notice("Ekspor lain sedang berjalan");
                    return;
                }
                pendingExportHandle=handle;
                try{
                    Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/octet-stream").putExtra(Intent.EXTRA_TITLE,name);
                    startActivityForResult(i,CREATE);
                }catch(Exception e){
                    pendingExportHandle=null;
                    deletePendingExport(handle);
                    notice("Pemilih berkas tidak tersedia");
                }
            });
        }
        @JavascriptInterface public void openProject(){
            if(!visible)return;
            runOnUiThread(()->{try{startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),OPEN);}catch(Exception e){notice("Pemilih berkas tidak tersedia");}});
        }
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request!=CREATE&&request!=OPEN)return;
        final String exportHandle=request==CREATE?pendingExportHandle:null;
        if(request==CREATE)pendingExportHandle=null;
        if(result!=RESULT_OK||data==null||data.getData()==null){
            if(request==CREATE)deletePendingExport(exportHandle);
            return;
        }
        final Uri uri=data.getData();
        if(!"content".equals(uri.getScheme())){
            if(request==CREATE)deletePendingExport(exportHandle);
            notice("Pilih dari penyimpanan Android");
            return;
        }
        new Thread(()->{
            try{
                if(request==CREATE){
                    if(!PendingExport.isSafeHandle(exportHandle))throw new IOException();
                    try(OutputStream out=getContentResolver().openOutputStream(uri,"wt")){
                        if(out==null)throw new IOException();
                        PendingExport.copyTo(getFilesDir(),exportHandle,out);
                    }
                    notice("Ekspor tersimpan");
                }else if(request==OPEN){
                    try(InputStream in=getContentResolver().openInputStream(uri);ByteArrayOutputStream buf=new ByteArrayOutputStream()){
                        if(in==null)throw new IOException();
                        byte[] part=new byte[16384];int n;
                        while((n=in.read(part))!=-1){if(buf.size()+n>4500000)throw new IOException();buf.write(part,0,n);}
                        host.queueImport(Base64.getEncoder().encodeToString(buf.toByteArray()));
                    }
                }
            }catch(Exception e){notice("Gagal memproses berkas. Ukuran maksimum proyek 4,5 MB.");}
            finally{if(request==CREATE)deletePendingExport(exportHandle);}
        },"Raut-files").start();
    }
}
