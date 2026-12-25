#pragma once
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <mutex>
#include <memory>
#include <string>
#include <vector>

namespace goobi {
struct Asset;
struct Command {
    int op=0, shape=0, mask=0;
    uint32_t scene=0, object=0;
    int64_t generation=0;
    float v[12]{};
    std::shared_ptr<Asset> asset;
    std::vector<float> geometry;
};
inline std::string error(const char* reason) {
    return std::string("{\"error\":\"")+reason+"\"}";
}
// One network waiter. The SDL thread consumes the request under the same
// lock used for revocation: an expired or cancelled slot can never run later.
class Queue {
    using Clock=std::chrono::steady_clock;
    std::mutex mu;
    std::condition_variable ready;
    int64_t current=0;
    bool writable=false;
    struct Slot { Command cmd; Clock::time_point until; std::string result; };
    Slot* pending=nullptr;
    void finish(std::string reply) {
        pending->result=std::move(reply);
        pending=nullptr;
        ready.notify_all();
    }
public:
    void grant(int64_t generation,bool canEdit) {
        std::lock_guard<std::mutex> lock(mu);
        current=generation;
        writable=canEdit && current!=0;
        if(pending) finish(error("REVOKED"));
    }
    std::string invoke(int64_t generation,const Command& command,int milliseconds) {
        std::unique_lock<std::mutex> lock(mu);
        if(!generation || generation!=current) return error("REVOKED");
        if(command.op<0 || command.op>9) return error("UNSUPPORTED");
        if(!writable && command.op>=2 && command.op!=6) return error("READ_ONLY");
        if(pending) return error("BUSY");
        Slot slot{command,Clock::now()+std::chrono::milliseconds(milliseconds),{}};
        pending=&slot;
        if(!ready.wait_until(lock,slot.until,[&]{return pending!=&slot;})) finish(error("TIMEOUT"));
        return slot.result;
    }
    template<typename Fn> bool pump(Fn execute) {
        std::lock_guard<std::mutex> lock(mu);
        if(!pending) return false;
        if(Clock::now()>=pending->until){ finish(error("TIMEOUT"));return false; }
        try {finish(execute(pending->cmd));}catch(...){finish(error("EDITOR_ERROR"));}
        return true;
    }
};
}