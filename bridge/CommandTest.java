package com.whisk3d;
import org.json.JSONObject;
public final class CommandTest {
  static GoobiCommand read(String name,String s) throws Exception { return GoobiCommand.parse(name,new JSONObject(s)); }
  static void bad(String name,String s) throws Exception {
    try { read(name,s);throw new AssertionError(name+" accepted invalid input"); } catch(IllegalArgumentException expected) {}
  }
  public static void main(String[] args) throws Exception {
    assert read("goobi_scene","{}").op==1;
    assert read("goobi_bridge_status","{}").op==0;
    String ids="{\"sceneId\":33,\"session\":\"3c441b82-cbfa-4a92-a848-222e9c6e25b1\",";
    assert read("goobi_add",ids+"\"shape\":\"sphere\"}").shape==1;
    GoobiCommand v=read("goobi_vessel",ids+"\"shape\":\"mug\",\"position\":[0,0,2]}");
    assert v.op==4 && v.mask==1 && v.values[2]==2 && v.shape==0;
    bad("goobi_vessel",ids+"\"shape\":\"tea\"}");bad("goobi_vessel",ids+"\"shape\":\"mug\",\"position\":[0,0,false]}");
    String tri="\"vertices\":[[0,0,0],[1,0,0],[0,1,0]],\"triangles\":[[0,1,2]]}";
    assert read("goobi_mesh",ids+tri).op==5;
    bad("goobi_mesh",ids+tri.replace("[0,1,2]","[0,1,3]"));bad("goobi_mesh",ids+tri.replace("[0,1,2]","[0,1,1]"));
    bad("goobi_mesh",ids+tri.replace("[0,1,0]","[0,1,null]"));
    String t=ids+"\"objectId\":99,";
    GoobiCommand c=read("goobi_transform",t+"\"position\":[4,-2,3],\"scale\":[1,2,0.5]}");
    assert c.objectId==99 && c.sceneId==33 && c.op==3 && c.mask==5 && c.values[1]==-2 && c.values[8]==.5f;
    bad("goobi_add",ids+"\"shape\":\"script\"}");bad("shell","{}");bad("goobi_scene","{\"path\":1}");
    for(String x:new String[]{"[1,2]","[1,2,3,4]","[0,1,1]","[1,9999,1]","[true,1,2]","[\"1\",1,1]"})bad("goobi_transform",t+"\"scale\":"+x+"}");
    bad("goobi_transform",ids+"\"objectId\":1}");bad("goobi_transform",ids+"\"objectId\":1.5,\"rotation\":[0,0,0]}");
    assert read("goobi_materials",ids+"\"objectId\":22}").op==6;
    String slot=t+"\"slot\":3,";
    GoobiCommand paint=read("goobi_material",slot+"\"color\":\"#00AAbb\",\"emission\":\"#00001a\",\"specular\":\"#ffffff\",\"metallic\":1,\"roughness\":0.4,\"shininess\":87}");
    assert paint.op==7 && paint.shape==3 && paint.mask==63 && paint.values[1]>.66f && paint.values[2]<.74f && paint.values[5]>.1f && paint.values[6]==1.f && paint.values[10]==1.f && paint.values[11]==87;
    for(String x:new String[]{"\"color\":false","\"emission\":\"#ffx333\"","\"metallic\":1.1","\"shininess\":-1","\"url\":\"x\""})bad("goobi_material",slot+x+"}");
    bad("goobi_material",t+"\"slot\":0}");bad("goobi_material",t+"\"slot\":64,\"color\":\"#000000\"}");
    String start=ids+"\"sha256\":\""+"ab".repeat(32)+"\",\"bytes\":";
    assert read("goobi_asset_begin",start+"1000,\"position\":[1,2,3]}").op==8;
    bad("goobi_asset_begin",start+"12582913}");bad("goobi_asset_begin",start+"1,\"file\":\"a\"}");
    String trans=ids+"\"transfer\":\""+"01".repeat(16)+"\"";
    assert read("goobi_asset_commit",trans+"}").op==9;
    assert read("goobi_asset_chunk",trans+",\"offset\":0,\"data\":\"eA==\"}").op==10;
    assert read("goobi_asset_cancel",trans+"}").op==11;
    bad("goobi_asset_commit",trans+",\"data\":\"eA==\"}");bad("goobi_asset_chunk",trans+",\"offset\":-1,\"data\":\"eA==\"}");
    System.out.println("PASS material RGB, emission, PBR, offsets and transfers");
    System.out.println("Command parser: status, scene, add, transform, invalid shape, vector and ID OK");
  }
}
