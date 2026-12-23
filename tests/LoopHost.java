package id.goobi.raut;
import java.io.*;
import java.nio.charset.StandardCharsets;
// Desktop integration harness: stdin/out replaces Android's evaluateJavascript only.
public class LoopHost {
    public static void main(String[] args)throws Exception {
        BufferedReader in=new BufferedReader(new InputStreamReader(System.in,StandardCharsets.UTF_8));
        try(Loop loop=new Loop(data->{System.out.println(data);return in.readLine();})){
            System.out.println(loop.secret);
            Thread.sleep(55000);
        }
    }
}
