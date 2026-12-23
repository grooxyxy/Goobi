package id.goobi.raut;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
public class LoopTest {
    static int probe(String method,String token,String other) throws Exception {
        HttpURLConnection c=(HttpURLConnection)new URL("http://127.0.0.1:8765/mcp").openConnection();
        c.setRequestMethod(method);c.setRequestProperty("Content-Type","application/json");
        c.setRequestProperty("Authorization","Bearer "+token);
        if(other!=null)c.setRequestProperty("Origin",other);
        if(method.equals("POST")){c.setDoOutput(true);c.getOutputStream().write("{}".getBytes(StandardCharsets.UTF_8));}
        int r=c.getResponseCode(); c.disconnect();return r;
    }
    public static void main(String[] args)throws Exception{
        try{Class.forName("id.goobi.raut.Loop");}catch(ClassNotFoundException e){throw new AssertionError("Missing Android MCP transport");}
        System.setProperty("sun.net.http.allowRestrictedHeaders","true");
        try(Loop loop=new Loop(data->"{}")){
            assert probe("POST","invalid",null)==401;
            assert probe("GET",loop.secret,null)==405;
            assert probe("POST",loop.secret,"https://example.org")==403;
            assert probe("POST",loop.secret,null)==200;
        }
        System.out.println("MCP loopback: auth, GET, Origin, POST, shutdown OK");
    }
}