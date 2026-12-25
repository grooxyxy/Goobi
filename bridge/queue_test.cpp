// Run the actual queue on two threads, without an Android VM.
#include <thread>
#include <future>
#include <cassert>
#include <iostream>
#include "../main/app/GoobiQueue.h"
int main(){
    using namespace goobi;
    Queue q;
    Command read{}; read.op=1;
    Command add{}; add.op=2;
    auto process=[](const Command& cmd){return cmd.op==2?"added":"read";};
    q.grant(10,false);
    assert(q.invoke(10,add,10).find("READ_ONLY")!=std::string::npos);
    Command model{};model.op=4;
    assert(q.invoke(10,model,10).find("READ_ONLY")!=std::string::npos);
    Command paint{};paint.op=7;
    for(int op:{7,8,9}){paint.op=op;assert(q.invoke(10,paint,5).find("READ_ONLY")!=std::string::npos);}
    paint.op=6;assert(q.invoke(10,paint,5).find("TIMEOUT")!=std::string::npos);
    paint.op=10;assert(q.invoke(10,paint,5).find("UNSUPPORTED")!=std::string::npos);
    auto f=std::async(std::launch::async,[&]{return q.invoke(10,read,1000);});
    for(int i=0;i<500&&!q.pump(process);i++)std::this_thread::sleep_for(std::chrono::milliseconds(1));
    assert(f.get()=="read");
    q.grant(11,true);
    assert(q.invoke(10,read,10).find("REVOKED")!=std::string::npos);
    f=std::async(std::launch::async,[&]{return q.invoke(11,add,1000);});
    std::this_thread::sleep_for(std::chrono::milliseconds(15));
    q.grant(12,false);
    assert(f.get().find("REVOKED")!=std::string::npos);
    assert(!q.pump(process));
    q.grant(13,true);
    assert(q.invoke(13,add,10).find("TIMEOUT")!=std::string::npos);
    assert(!q.pump(process));
    f=std::async(std::launch::async,[&]{return q.invoke(13,add,1000);});
    for(int i=0;i<500&&!q.pump(process);i++)std::this_thread::sleep_for(std::chrono::milliseconds(1));
    assert(f.get()=="added");
    q.grant(0,false);
    assert(q.invoke(0,read,10).find("REVOKED")!=std::string::npos);
    std::cout<<"Queue: read, explicit edit, generation change, timeout, revoke OK\n";
}
