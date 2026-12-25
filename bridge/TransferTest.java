package com.whisk3d;
import java.util.Arrays;
import org.json.JSONObject;
public class TransferTest {
    static void rejected(Runnable r){try{r.run();throw new AssertionError();}catch(IllegalArgumentException ok){}}
    public static void main(String[] args) throws Exception {
        GoobiCommand cmd=new GoobiCommand();cmd.size=3;cmd.sceneId=1;cmd.sha256="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
        GoobiTransfer a=new GoobiTransfer(cmd,22,3,0);cmd.transfer=a.id;
        assert a.matches(cmd,22,100) && !a.matches(cmd,23,100) && !a.matches(cmd,22,99999999);
        cmd.sceneId=2;assert !a.matches(cmd,22,100);cmd.sceneId=1;
        rejected(()->a.write(1,new byte[]{1}));rejected(()->a.write(0,new byte[4]));
        a.write(0,new byte[]{97});assert !a.valid();rejected(()->a.write(0,new byte[]{99}));
        a.write(1,new byte[]{98,99});assert a.valid();a.bytes[2]=0;assert !a.valid();
        System.out.println("PASS duplicate offsets, TTL, session and scene binding, capacity and SHA256");
    }
}
