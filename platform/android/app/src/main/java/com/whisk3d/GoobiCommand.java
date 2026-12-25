package com.whisk3d;

import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;

// Parse into a closed, typed command set. No arbitrary text reaches the native engine.
final class GoobiCommand {
    int op,shape,mask;
    long sceneId,objectId;
    String transfer,sha256,data;
    int size,offset;
    boolean write(){return op>=2 && op!=6;}
    private static double bounded(Object v,double lo,double hi){
        require(v instanceof Number);double x=((Number)v).doubleValue();require(x>=lo && x<=hi);return x;
    }
    private static int integer(Object v,int lo,int hi){double x=bounded(v,lo,hi);require(x==(int)x);return (int)x;}
    private static String checked(Object v,String pattern){require(v instanceof String && ((String)v).matches(pattern));return (String)v;}

    float[] values=new float[9];
    private static void require(boolean ok){if(!ok)throw new IllegalArgumentException();}
    private static long id(Object x){
        require(x instanceof Number);
        long n=((Number)x).longValue();
        require(n>0 && n<=4294967295L && ((Number)x).doubleValue()==n);
        return n;
    }
    static GoobiCommand parse(String name,JSONObject args){
        GoobiCommand c=new GoobiCommand();
        if(name.equals("goobi_bridge_status") || name.equals("goobi_scene")) {
            require(args.length()==0);c.op=name.equals("goobi_scene")?1:0;return c;
        }
        require(args.opt("session") instanceof String && args.optString("session").matches("[a-f0-9-]{36}"));
        c.sceneId=id(args.opt("sceneId"));
        if(name.equals("goobi_materials") || name.equals("goobi_material")){
            c.objectId=id(args.opt("objectId"));
            if(name.equals("goobi_materials")){require(args.length()==3);c.op=6;return c;}
            c.op=7;c.shape=integer(args.opt("slot"),0,63);c.values=new float[12];
            String[] prop={"color","emission","specular","roughness","metallic","shininess"};
            for(int i=0;i<prop.length;i++)if(args.has(prop[i])){
                Object val=args.opt(prop[i]);
                if(i<3){
                    String hex=checked(val,"#[0-9a-fA-F]{6}");
                    for(int j=0;j<3;j++)c.values[3*i+j]=Integer.parseInt(hex.substring(1+j*2,3+j*2),16)/255f;
                }else c.values[i+6]=(float)bounded(val,0,i==5?128:1);
                c.mask|=1<<i;
            }
            require(c.mask!=0 && args.length()==4+Integer.bitCount(c.mask));return c;
        }
        if(name.equals("goobi_asset_begin")){
            c.op=8;c.sha256=checked(args.opt("sha256"),"[0-9a-f]{64}");c.size=integer(args.opt("bytes"),1,12582912);
            if(args.has("position")){
                JSONArray p=args.optJSONArray("position"); require(p!=null && p.length()==3);
                for(int i=0;i<3;i++)c.values[i]=(float)bounded(p.opt(i),-10000,10000);
            }
            require(args.length()==(args.has("position")?5:4));return c;
        }
        if(name.startsWith("goobi_asset_")){
            c.transfer=checked(args.opt("transfer"),"[a-f0-9]{32}");
            if(name.equals("goobi_asset_chunk")){
                c.op=10;c.offset=integer(args.opt("offset"),0,12582911);
                Object v=args.opt("data");require(args.length()==5 && v instanceof String);c.data=(String)v;
                int n=c.data.length();require(n>=4 && n<=262144 && n%4==0);
                for(int i=0;i<n;i++){
                    char d=c.data.charAt(i);
                    require(d>='a'&&d<='z'||d>='A'&&d<='Z'||d>='0'&&d<='9'||d=='+'||d=='/'||d=='='&&i>=n-2&&(i==n-1||c.data.charAt(i+1)=='='));
                }
            }else{
                require(args.length()==3 && (name.equals("goobi_asset_commit")||name.equals("goobi_asset_cancel")));
                c.op=name.equals("goobi_asset_commit")?9:11;
            }
            return c;
        }
        require(name.equals("goobi_add") || name.equals("goobi_transform") || name.equals("goobi_vessel") || name.equals("goobi_mesh"));
        if(name.equals("goobi_add")){
            c.op=2;
            c.shape=Arrays.asList("cube","sphere","plane","cone","cylinder").indexOf(args.opt("shape"));
            require(c.shape>=0 && args.length()==3);return c;
        }
        if(name.equals("goobi_mesh")){
            c.op=5;JSONArray points=args.optJSONArray("vertices"),faces=args.optJSONArray("triangles");
            require(points!=null && points.length()>=3 && points.length()<=256 && faces!=null && faces.length()>=1 && faces.length()<=512);
            require(args.length()==(args.has("position")?5:4));
            c.shape=points.length();c.values=new float[9+3*(c.shape+faces.length())];
            int pos=9;
            for(JSONArray data:new JSONArray[]{points,faces})for(int i=0;i<data.length();i++){
                JSONArray row=data.optJSONArray(i);require(row!=null && row.length()==3);
                for(int j=0;j<3;j++){
                    Object o=row.opt(j);require(o instanceof Number);double n=((Number)o).doubleValue();
                    if(data==points)require(Math.abs(n)<=1000);
                    else { require(n>=0 && n<c.shape && n==(int)n);for(int k=1;k<=j;k++)require(n!=c.values[pos-k]); }
                    c.values[pos++]=(float)n;
                }
            }
        }else if(name.equals("goobi_vessel")){
            c.op=4;
            c.shape=Arrays.asList("mug","tumbler","bowl","vase","bottle").indexOf(args.opt("shape"));
            require(c.shape>=0 && !args.has("rotation") && !args.has("scale"));
        }else{c.op=3;c.objectId=id(args.opt("objectId"));}
        String[] props={"position","rotation","scale"};
        for(int i=0;i<3;i++)if(args.has(props[i])){
            JSONArray a=args.optJSONArray(props[i]);require(a!=null && a.length()==3);
            for(int j=0;j<3;j++){
                Object v=a.opt(j);require(v instanceof Number);
                double x=((Number)v).doubleValue();
                require(i==2?x>=0.001 && x<=1000:Math.abs(x)<=(i==0?10000:3600));
                c.values[3*i+j]=(float)x;
            }
            c.mask|=1<<i;
        }
        require(c.op==5 ? c.mask<=1 : (c.op==4 || c.mask!=0) && args.length()==3+Integer.bitCount(c.mask));
        return c;
    }
}