package com.whisk3d;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.RelativeLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;
import static android.view.ViewGroup.LayoutParams.MATCH_PARENT;
import static android.view.ViewGroup.LayoutParams.WRAP_CONTENT;

/** A native, non-modal connection panel over the actual SDL editor. */
final class GoobiPanel implements GoobiBridge.Observer {
    private final Whisk3DActivity a;
    private final FrameLayout shade;
    private final TextView badge, status, pairing, action, lamp, codeButton, revokeButton;
    private static native int nativeLightsMode();
    private static native void nativeToggleLights();
    private static native void nativeStableLights();
    private final Switch writable;
    private GoobiBridge bridge;
    private boolean disposed;
    private static final int INK=0xff11171c, CARD=0xff1a2128, MUTED=0xffa9b8c3, WHITE=0xfff0f6f7,
            MINT=0xff61e6c1, MID=0xff25313b, WARM=0xffffbb89;
    private int dp(int n){return Math.round(n*a.getResources().getDisplayMetrics().density);}
    private GradientDrawable fill(int color,int radius){
        GradientDrawable bg=new GradientDrawable();bg.setColor(color);bg.setCornerRadius(dp(radius));return bg;
    }
    private TextView label(String s,int size,int color,boolean bold){
        TextView t=new TextView(a);t.setText(s);t.setTextColor(color);t.setTextSize(size);
        t.setTypeface(Typeface.create(bold?"sans-serif-medium":"sans-serif",Typeface.NORMAL));
        t.setGravity(Gravity.CENTER_VERTICAL);t.setIncludeFontPadding(false);return t;
    }
    private TextView button(String s, View.OnClickListener click){
        TextView v=label(s,15,WHITE,true);v.setGravity(Gravity.CENTER);v.setMinHeight(dp(48));
        v.setPadding(dp(12),dp(6),dp(12),dp(6));v.setBackground(fill(MID,10));
        v.setOnClickListener(click);v.setFocusable(true);v.setFilterTouchesWhenObscured(true);return v;
    }
    private LinearLayout row(){LinearLayout l=new LinearLayout(a);l.setGravity(Gravity.CENTER_VERTICAL);return l;}
    private void add(LinearLayout parent,View v,int gap){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(MATCH_PARENT,WRAP_CONTENT);p.topMargin=dp(gap);parent.addView(v,p);
    }
    GoobiPanel(Whisk3DActivity activity,ViewGroup root,View surface){
        a=activity;
        int height=dp(48);
        // Keep the SDL surface clear of the bar; SDL still calculates touch coordinates against its own size.
        RelativeLayout.LayoutParams surf=new RelativeLayout.LayoutParams(MATCH_PARENT,MATCH_PARENT);
        surf.topMargin=height;surface.setLayoutParams(surf);
        LinearLayout bar=row();bar.setPadding(dp(12),0,dp(8),0);bar.setBackgroundColor(INK);
        ImageView mark=new ImageView(a);mark.setImageResource(R.mipmap.ic_launcher);
        bar.addView(mark,dp(32),dp(32));
        TextView title=label("Goobi",19,WHITE,true);title.setPadding(dp(6),0,0,0);
        title.setSingleLine(true);title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        bar.addView(title,new LinearLayout.LayoutParams(0,MATCH_PARENT,1));
        lamp=button("Lampu",v->nativeToggleLights());lamp.setTextSize(13);lamp.setSingleLine(true);
        lamp.setOnLongClickListener(v->{nativeStableLights();return true;});
        lamp.setPadding(dp(10),0,dp(10),0);lamp.setMinHeight(dp(36));
        bar.addView(lamp,WRAP_CONTENT,dp(36));refreshLights();
        badge=button("",v->toggle());badge.setTextSize(13);badge.setContentDescription("Panel Goobi");
        bar.addView(badge,WRAP_CONTENT,height);
        root.addView(bar,new RelativeLayout.LayoutParams(MATCH_PARENT,height));
        shade=new FrameLayout(a);shade.setBackgroundColor(0x8303090e);shade.setVisibility(View.GONE);
        shade.setOnClickListener(v->close());
        ScrollView scroll=new ScrollView(a);scroll.setBackground(fill(CARD,18));scroll.setElevation(dp(8));
        LinearLayout body=new LinearLayout(a);body.setOrientation(LinearLayout.VERTICAL);
        body.setClickable(true);body.setPadding(dp(20),dp(12),dp(20),dp(18));
        LinearLayout head=row();head.addView(label("Koneksi AI",21,WHITE,true),new LinearLayout.LayoutParams(0,WRAP_CONTENT,1));
        TextView done=button("Tutup",v->close());done.setTextSize(14);done.setBackgroundColor(CARD);done.setTextColor(MINT);
        head.addView(done);add(body,head,0);
        status=label("",14,MINT,true);status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        add(body,status,3);
        add(body,label("ID HP hanya untuk pemasangan pertama di Hermes. Untuk Claude, OpenCode, atau ChatGPT, hubungkan dulu lalu salin URL MCP.",14,MUTED,false),15);
        pairing=button("Salin ID HP",v->copy());add(body,pairing,12);
        writable=new Switch(a);writable.setText("Izinkan edit sesi ini");writable.setTextColor(WHITE);writable.setTextSize(16);
        writable.setMinHeight(dp(48));writable.setFilterTouchesWhenObscured(true);
        writable.setOnCheckedChangeListener((b,on)->{if(bridge!=null)bridge.edit(on);});add(body,writable,9);
        add(body,label("Forge 0.6 dapat memperbarui komponen yang dikirim pada sesi ini. Izin edit tetap aktif saat pindah aplikasi. Untuk berhenti, pilih Putuskan atau tutup Goobi. Setelah jaringan terputus, sesi baru hanya bisa membaca.",13,MUTED,false),0);
        action=button("Hubungkan",v->{if(bridge==null)return;if(bridge.busy())bridge.disconnect();else connect();refresh();});
        add(body,action,16);
        LinearLayout clients=row();
        TextView url=button("Salin URL MCP",v->{
            String endpoint=BuildConfig.GOOBI_WS.replaceFirst("^wss:","https:").replaceFirst("^ws:","http:").replaceFirst("/device$","/mcp");
            toClipboard("URL Goobi",endpoint,false);Toast.makeText(a,"URL MCP disalin",Toast.LENGTH_SHORT).show();
        });
        codeButton=button("Salin kode AI",v->access(false));
        clients.addView(url,new LinearLayout.LayoutParams(0,WRAP_CONTENT,1));
        LinearLayout.LayoutParams half=new LinearLayout.LayoutParams(0,WRAP_CONTENT,1);half.leftMargin=dp(6);
        clients.addView(codeButton,half);add(body,clients,10);
        add(body,label("Tempel kode sekali pakai hanya di halaman izin Goobi. Berlaku 3 menit. Jangan kirim ke chat. Izin edit berlaku untuk semua klien terhubung.",13,MUTED,false),7);
        revokeButton=button("Cabut akses semua AI selain Hermes",v->new android.app.AlertDialog.Builder(a)
            .setMessage("Putus akses OAuth semua klien? Pasangan HP dan token utama Hermes tetap aktif.")
            .setNegativeButton("Batal",null).setPositiveButton("Cabut",(d,i)->access(true)).show());
        revokeButton.setTextSize(13);revokeButton.setTextColor(WARM);revokeButton.setBackgroundColor(CARD);add(body,revokeButton,2);
        TextView local=button("Izin berkas lokal  ·  opsional",v->{close();a.requestLocalFiles();});
        local.setTextColor(MUTED);local.setTextSize(13);local.setBackgroundColor(CARD);add(body,local,5);
        TextView credit=label("Goobi 0.3.0   /   Whisk3D + SDL2",12,MUTED,false);credit.setGravity(Gravity.CENTER);add(body,credit,2);
        scroll.addView(body,new ScrollView.LayoutParams(MATCH_PARENT,WRAP_CONTENT));
        FrameLayout.LayoutParams p=new FrameLayout.LayoutParams(MATCH_PARENT,WRAP_CONTENT,Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL);
        p.setMargins(dp(8),dp(8),dp(8),dp(8));shade.addView(scroll,p);
        shade.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{
            int width=Math.max(1,Math.min(r-l-dp(16),dp(480)));
            if(p.width!=width){p.width=width;scroll.setLayoutParams(p);}
        });
        root.addView(shade,new RelativeLayout.LayoutParams(MATCH_PARENT,MATCH_PARENT));
        try {bridge=new GoobiBridge(a,this);}catch(Exception ignored){}
        refresh();
    }
    void refreshLights(){
        if(disposed)return;
        int mode=nativeLightsMode();boolean on=mode>=1;
        lamp.setText(mode==2?"Stabil":"Lampu");
        if(mode==2 && !disposed)Toast.makeText(a,"Pratinjau stabil · tanpa bayangan real-time. Tahan lagi untuk kembali.",Toast.LENGTH_SHORT).show();
        lamp.setEnabled(mode>=0);lamp.setSelected(on);
        lamp.setTextColor(on?INK:MUTED);lamp.setBackground(fill(on?MINT:MID,10));
        lamp.setContentDescription(mode<0?"Lampu · buka tampilan 3D":mode==2?"Stabil · tahan untuk bayangan":on?"Lampu · tahan untuk mode stabil":"Lampu · tampilkan cahaya objek");
    }
    private void access(boolean revoke){
        if(bridge==null || !bridge.access(revoke))Toast.makeText(a,"Hubungkan Goobi dulu",Toast.LENGTH_SHORT).show();
    }
    private void toClipboard(String title,String value,boolean sensitive){
        ClipData clip=ClipData.newPlainText(title,value);
        if(sensitive && android.os.Build.VERSION.SDK_INT>=24){
            android.os.PersistableBundle extra=new android.os.PersistableBundle();
            extra.putBoolean("android.content.extra.IS_SENSITIVE",true);clip.getDescription().setExtras(extra);
        }
        ((ClipboardManager)a.getSystemService(Context.CLIPBOARD_SERVICE)).setPrimaryClip(clip);
    }
    public void approved(String code){
        if(disposed)return;
        if(code!=null){
            toClipboard("Goobi",code,true);codeButton.setContentDescription("Kode AI disalin");
            codeButton.postDelayed(()->codeButton.setContentDescription(null),6000);
        }
        Toast.makeText(a,code!=null?"Kode AI disalin · berlaku 3 menit":"Akses OAuth dicabut",Toast.LENGTH_SHORT).show();
    }
    private void copy(){
        if(bridge==null)return;
        ClipboardManager cb=(ClipboardManager)a.getSystemService(Context.CLIPBOARD_SERVICE);
        cb.setPrimaryClip(ClipData.newPlainText("ID publik Goobi",bridge.fingerprint));
        if(android.os.Build.VERSION.SDK_INT<33) Toast.makeText(a,"ID publik disalin",Toast.LENGTH_SHORT).show();
    }
    private void toggle(){if(!close()){refresh();shade.setVisibility(View.VISIBLE);shade.bringToFront();}}
    boolean close(){if(shade.getVisibility()!=View.VISIBLE)return false;shade.setVisibility(View.GONE);return true;}
    private void connect(){
        bridge.connect();
        if(bridge.busy() && android.os.Build.VERSION.SDK_INT>=33 &&
                a.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED &&
                !a.getSharedPreferences("goobi_ui",Context.MODE_PRIVATE).getBoolean("notificationAsked",false)){
            a.getSharedPreferences("goobi_ui",Context.MODE_PRIVATE).edit().putBoolean("notificationAsked",true).apply();
            a.requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},919);
        }
    }
    void dispose(){disposed=true;if(bridge!=null)bridge.disconnect();}
    public void refresh(){
        if(disposed)return;
        boolean busy=bridge!=null && bridge.busy(), live=bridge!=null && bridge.connected(), edit=live && bridge.editing();
        badge.setText(edit?"●  MCP · Edit":live?"●  MCP · Baca":busy?"◌  MCP …":"○  MCP · Offline");
        badge.setTextColor(edit?WARM:live?MINT:MUTED);badge.setBackgroundColor(INK);
        status.setText(bridge==null?"ID HP tidak tersedia":bridge.status());status.setTextColor(edit?WARM:MINT);
        pairing.setEnabled(bridge!=null);action.setEnabled(bridge!=null);
        if(bridge!=null){
            String id=bridge.fingerprint;
            pairing.setText("Salin ID HP   ·   "+id.substring(0,6)+"…"+id.substring(58));
            pairing.setContentDescription("Salin ID publik Goobi: "+id);
        }
        for(TextView t:new TextView[]{codeButton,revokeButton}){t.setEnabled(live);t.setAlpha(live?1f:.52f);}
        writable.setEnabled(live);writable.setChecked(edit);writable.setAlpha(live?1f:0.5f);
        action.setText(live?"Putuskan":busy?"Batalkan":"Hubungkan");
        action.setTextColor(busy?WHITE:INK);action.setBackground(fill(busy?MID:MINT,10));
    }
}