package com.whisk3d;
import java.security.MessageDigest;
import java.util.UUID;

// One bounded in-memory upload per grant. Never record a package or client path on disk.
final class GoobiTransfer {
    final String id=UUID.randomUUID().toString().replace("-","");
    final long grant,revision,scene,expires;
    final float[] position;
    final String digest;
    final byte[] bytes;
    int offset;
    GoobiTransfer(GoobiCommand c,long generation,long snapshot,long now){
        if(c.size<1||c.size>12582912)throw new IllegalArgumentException();
        scene=c.sceneId;position=c.values.clone();grant=generation;revision=snapshot;
        digest=c.sha256;bytes=new byte[c.size];expires=now+300000;
    }
    boolean matches(GoobiCommand c,long generation,long now){
        return now<expires && generation==grant && c.sceneId==scene && id.equals(c.transfer);
    }
    void write(int start,byte[] chunk){
        if(start!=offset||chunk.length<1||chunk.length>196608||chunk.length>bytes.length-offset)throw new IllegalArgumentException();
        System.arraycopy(chunk,0,bytes,offset,chunk.length);offset+=chunk.length;
    }
    boolean valid() throws Exception {
        if(offset!=bytes.length)return false;
        byte[] sum=MessageDigest.getInstance("SHA-256").digest(bytes);
        for(int i=0;i<sum.length;i++)if((sum[i]&255)!=Integer.parseInt(digest.substring(i*2,i*2+2),16))return false;
        return true;
    }
}
