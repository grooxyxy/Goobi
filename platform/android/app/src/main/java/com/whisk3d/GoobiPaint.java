package com.whisk3d;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

// Decode only the bounded, embedded PNG. The engine receives re-encoded pixels
// in a phone-created cache file, never a caller-supplied path or project archive.
final class GoobiPaint {
    private static void require(boolean ok) throws IOException {if(!ok)throw new IOException();}
    static File prepare(Context app,GoobiTransfer t) throws Exception {
        byte[] raw=t.bytes;ByteBuffer b=ByteBuffer.wrap(raw).order(ByteOrder.LITTLE_ENDIAN);
        int kind=b.getInt();require(kind==0x31414247||kind==0x31464247||kind==0x31504247);int name=b.get()&255;require(name>0&&name<=48);
        b.position(8+name);int count=b.getInt(),start=b.position();if(count==0)return null;
        require(count>=33&&count<=8388608&&count<=b.remaining());b.order(ByteOrder.BIG_ENDIAN);
        require(b.getLong()==0x89504e470d0a1a0aL&&b.getInt()==13&&b.getInt()==0x49484452);
        int w=b.getInt(),h=b.getInt();require(w>0&&w<=2048&&h>0&&h<=2048);
        int depth=b.get(),type=b.get();require(depth==8&&(type==2||type==6));
        b.position(start+8);int end=start+count;boolean last=false;
        while(b.position()<end){
            require(end-b.position()>=12);int n=b.getInt(),tag=b.getInt();require(n>=0&&n<=end-b.position()-4);
            require(tag!=0x6163544c&&tag!=0x69434350&&tag!=0x7a545874&&tag!=0x69545874);
            if(tag==0x49484452)require(b.position()==start+16);
            b.position(b.position()+n+4);
            if(tag==0x49454e44){require(n==0&&b.position()==end);last=true;}
        }
        require(last);
        File dir=new File(app.getCacheDir(),"goobi-paint");require(dir.isDirectory()||dir.mkdir());
        long space=0;File[] old=dir.listFiles();require(old!=null&&old.length<256);for(File f:old)space+=f.length();
        require(space<96L*1024*1024 && dir.getUsableSpace()>48L*1024*1024);
        BitmapFactory.Options opts=new BitmapFactory.Options();opts.inScaled=false;opts.inPreferredConfig=Bitmap.Config.ARGB_8888;
        Bitmap png=BitmapFactory.decodeByteArray(raw,start,count,opts);require(png!=null);
        File dest=null;boolean ok=false;
        try{
            require(png.getWidth()==w && png.getHeight()==h);
            dest=File.createTempFile("paint-",".png",dir);
            try(FileOutputStream out=new FileOutputStream(dest)){require(png.compress(Bitmap.CompressFormat.PNG,100,out));}
            ok=true;return dest;
        }finally{png.recycle();if(!ok&&dest!=null)dest.delete();}
    }
}
