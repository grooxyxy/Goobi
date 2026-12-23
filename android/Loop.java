package id.goobi.raut;

import java.io.*;
import java.net.*;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.*;
import static java.nio.charset.StandardCharsets.*;

/** Stateless JSON-only MCP transport. No LAN listener, browser origins or redirects. */
final class Loop implements Closeable {
    interface Handler { String call(String base64) throws Exception; }
    private final Handler handler;
    private final ServerSocket listener;
    private volatile Socket active;
    final String secret;

    Loop(Handler handler) throws IOException {
        this.handler = handler;
        byte[] nonce = new byte[15]; new SecureRandom().nextBytes(nonce);
        secret = Base64.getUrlEncoder().withoutPadding().encodeToString(nonce);
        listener = new ServerSocket();
        try {
            listener.setReuseAddress(true);
            listener.bind(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 8765), 6);
        } catch (IOException e) { listener.close(); throw e; }
        new Thread(this::serve, "Raut-local").start();
    }
    private void serve() {
        while (!listener.isClosed()) {
            try (Socket c = listener.accept()) {
                active = c;
                if (listener.isClosed()) return;
                c.setSoTimeout(3500);
                handle(c);
            } catch (IOException ignored) { /* closed or short client read */ }
            finally { active = null; }
        }
    }
    private static String line(InputStream in) throws IOException {
        StringBuilder b = new StringBuilder();
        while (b.length()<2048) {
            int x = in.read();
            if (x<0) throw new EOFException();
            if (x=='\n') return b.toString().trim();
            b.append((char)x);
        }
        throw new IOException("Header too large");
    }
    private void handle(Socket c) throws IOException {
        DataInputStream in = new DataInputStream(new BufferedInputStream(c.getInputStream()));
        OutputStream out = c.getOutputStream();
        String[] start=line(in).split(" ");
        if (start.length!=3 || !start[1].equals("/mcp")) { reply(out,404,""); return; }
        Map<String,String> h=new HashMap<>();
        for (;;) {
            String raw = line(in); if (raw.isEmpty()) break;
            int i=raw.indexOf(':');
            if (i<=0 || h.size()>=48 || h.put(raw.substring(0,i).trim().toLowerCase(Locale.ROOT),raw.substring(i+1).trim())!=null) {
                reply(out,400,"");return;
            }
        }
        String host=h.get("host");
        if (h.containsKey("origin") || !("127.0.0.1:8765".equals(host)||"localhost:8765".equals(host))) { reply(out,403,""); return; }
        if (!MessageDigest.isEqual(("Bearer "+secret).getBytes(UTF_8),h.getOrDefault("authorization","").getBytes(UTF_8))) { reply(out,401,"");return; }
        if (!start[0].equals("POST")) { reply(out,405,"");return; }
        if (!h.getOrDefault("content-type","").split(";",2)[0].trim().equalsIgnoreCase("application/json")) {reply(out,415,"");return;}
        if (h.containsKey("transfer-encoding")) {reply(out,400,"");return;}
        int length;
        try {length=Integer.parseInt(h.getOrDefault("content-length",""));}catch(NumberFormatException e){reply(out,411,"");return;}
        if (length<1 || length>65536) {reply(out,413,"");return;}
        byte[] data=new byte[length]; in.readFully(data);
        if(listener.isClosed()) return;
        String json;
        try {json=handler.call(Base64.getEncoder().encodeToString(data));}
        catch(Exception e){reply(out,503,"");return;}
        if(json==null || json.equals("null")) reply(out,202,"");else reply(out,200,json);
    }
    private static void reply(OutputStream out,int code,String body)throws IOException {
        byte[] b=body.getBytes(UTF_8);
        String header="HTTP/1.1 "+code+" "+(code==200?"OK":code==202?"Accepted":"Rejected")+"\r\n"+
            "Connection: close\r\nCache-Control: no-store\r\nContent-Type: application/json\r\n"+
            (code==405?"Allow: POST\r\n":"")+"Content-Length: "+b.length+"\r\n\r\n";
        out.write(header.getBytes(US_ASCII));out.write(b);out.flush();
    }
    public void close() {
        try { listener.close(); } catch(IOException ignored) {}
        Socket c=active; if(c!=null)try{c.close();}catch(IOException ignored){}
    }
}
