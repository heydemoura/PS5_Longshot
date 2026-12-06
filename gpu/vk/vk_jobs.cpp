// The worker threads (vk_jobs.h). As many as a third of the hardware threads (2 to 4): the game itself runs six
// virtual cores, and the replay thread is one of the busiest.
#include <algorithm>
#include <atomic>
#include <exception>
#include <condition_variable>
#include <deque>
#include <mutex>
#include <thread>
#include <vector>

#include "vk_jobs.h"
#ifdef __PROSPERO__
#include "jobs_gov.h"   // (the workers at once, by the free memory)
#endif
#ifdef TRACY_ENABLE
#include "../../host/hos_tracy.h"   // (LONGSHOT_TRACY: the profiler's zones; nothing in any other build)
#endif
#include "longshot_env.h"
#include "vk_internal.h"
#include "vk_draw.h"   // (ub_thread_off)

namespace mkwvk {
#ifdef __PROSPERO__
extern "C" uint64_t hos_ps5_direct_room(void);   // (host/ps5/win32_ps5.c: the title's free direct memory in all)
uint64_t ps5_tex_reserve();                      // (vk_texture.cpp: what is kept free for the game)
#endif
namespace {

std::mutex mu;
std::condition_variable work_cv, done_cv;
struct Entry {
    std::function<void()> fn;
    const std::atomic<bool>* flag;   // (what the job sets when done, for jobs_wait to find it while queued)
};
std::deque<Entry> queue;
std::atomic<int> pending{0};
bool started = false;
#ifdef __PROSPERO__
// (PS5) The workers that may run a job at once (jobs_gov.h), by the free direct memory, asked at most four times a second.
// Under mu. governed: RX_VK_JOB_WORKERS was not set, which fixes the number as before. RX_VK_JOB_ROOM_MB=<n>: the line in
// MiB in place of the textures' reserve, for a test
bool governed = false;
int allowed = 2, running = 0;
int allowed_now() {
    if (!governed) return 1 << 20;
    static std::chrono::steady_clock::time_point asked{};
    const auto t = std::chrono::steady_clock::now();
    if (t - asked < std::chrono::milliseconds(250)) return allowed;
    asked = t;
    static const uint64_t line = getenv("RX_VK_JOB_ROOM_MB") ? (uint64_t)atoll(getenv("RX_VK_JOB_ROOM_MB")) << 20 : ps5_tex_reserve();
    const uint64_t room = hos_ps5_direct_room();
    const int n = jobs_gov::next(allowed, room, line);
    if (n != allowed) {
        static int told = 0;
        if (told++ < 200)
            logf("vk: background workers: %d at once, were %d (%llu MiB of direct memory free)", n, allowed,
                 (unsigned long long)(room >> 20));
        allowed = n;
    }
    return allowed;
}
#endif

// (a job that throws: an exception escaping a worker ends the game at once (KERNELBASE's RaiseException with no handler).
// Resource jobs publish failure before the exception is logged, so their waiters finish.)
void run_guarded(std::function<void()>& fn) {
    try {
        fn();
    } catch (const std::exception& e) {
        static std::atomic<int> logged;
        if (logged++ < 20) logf("vk: a background job failed: %s", e.what());
    } catch (...) {
        static std::atomic<int> logged;
        if (logged++ < 20) logf("vk: a background job failed (not a std::exception)");
    }
}

// Wrap before queueing: shared workers, the serial worker and jobs_wait's stolen jobs all run the same recovery.
// The resource owns its failure representation (failed program, null pipeline, completed compute state).
std::function<void()> with_failure(std::function<void()> fn, std::function<void()> on_failure) {
    if (!on_failure) return fn;
    return [fn = std::move(fn), on_failure = std::move(on_failure)] {
        try {
            fn();
        } catch (...) {
            on_failure();
            throw;   // run_guarded still logs the original exception
        }
    };
}

void worker() {
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL);
    SetThreadDescription(GetCurrentThread(), L"mkw_vk worker");
#ifdef TRACY_ENABLE
    HT_THREAD_NAME("mkw_vk worker");
#endif
    ub_thread_off();
    for (;;) {
        std::function<void()> fn;
        {
            std::unique_lock lk(mu);
#ifdef __PROSPERO__   // (as many at once as the memory left allows: allowed_now. One that may not run sleeps until a job ends)
            work_cv.wait(lk, [] { return !queue.empty() && running < allowed_now(); });
            running++;
#else
            work_cv.wait(lk, [] { return !queue.empty(); });
#endif
            fn = std::move(queue.front().fn);
            queue.pop_front();
        }
#ifdef TRACY_ENABLE
        HT_SCOPE("worker job");   // (shader translation, a pipeline's build)
#endif
        run_guarded(fn);
        pending--;
#ifdef __PROSPERO__
        {
            std::lock_guard lk(mu);
            running--;
            if (!queue.empty()) work_cv.notify_one();   // (one held back by the number allowed: its turn)
        }
#endif
        jobs_notify();
    }
}

void start() {
#ifdef __PROSPERO__
    // (PS5: up to four, as many at once as the free memory allows: jobs_gov.h. Each translation in flight holds its own
    // working memory, and four at once, whatever the memory left, took the heap from 1.1 to 1.7 GB as an area's shaders
    // came in, when the game's own memory peaks too: the title's 13.2 GB ran out. RX_VK_JOB_WORKERS=<n>: n, fixed, as before)
    governed = !getenv("RX_VK_JOB_WORKERS");
    const unsigned n = governed ? (unsigned)jobs_gov::kMost : (unsigned)std::clamp(atoi(getenv("RX_VK_JOB_WORKERS")), 1, 8);
#else
    // (longshot: with 16 hardware threads or more, 6 workers, else a third of them, 2 to 4; RX_VK_WORKERS=<n>: n, 1 to 16.
    // device_policy.h workers: the rule and the switch, read as the device is made, before any job)
    const unsigned n = dev.policy.workers;
#endif
    for (unsigned i = 0; i < n; i++) std::thread(worker).detach();
    started = true;
#ifdef __PROSPERO__
    if (governed) {
        logf("vk: %u background workers (shader translation, pipelines), as many at once as the free memory allows", n);
        return;
    }
#endif
    logf("vk: %u background workers (shader translation, pipelines)", n);
}

} // namespace

void jobs_push(std::function<void()> fn, bool urgent, const std::atomic<bool>* flag, std::function<void()> on_failure) {
    fn = with_failure(std::move(fn), std::move(on_failure));
    std::lock_guard lk(mu);
    if (!started) start();
    pending++;
    if (urgent) queue.push_front({std::move(fn), flag});
    else queue.push_back({std::move(fn), flag});
    work_cv.notify_one();
}
// Intel's Windows driver: four of the game's big compute pipelines built at once by Intel's compiler (up to 58 s each) can
// freeze the whole PC. One thread builds them one at a time there, below normal priority, beside the shared workers.
// (longshot) Between two of its builds no compute build is under way: the moment Intel's pipeline cache fetch waits for
// (pipeline_cache_between_builds). first: the front lane, in order among its own
void jobs_push_serial(std::function<void()> fn, std::function<void()> on_failure, bool first) {
    fn = with_failure(std::move(fn), std::move(on_failure));
    static std::mutex smu;
    static std::condition_variable scv;
    static std::deque<std::function<void()>> sq, sq_first;
    static bool sstarted = false;
    std::lock_guard lk(smu);
    if (!sstarted) {
        sstarted = true;
        std::thread([] {
            SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL);
            SetThreadDescription(GetCurrentThread(), L"mkw_vk serial builds");
#ifdef TRACY_ENABLE
            HT_THREAD_NAME("mkw_vk serial builds");
#endif
            ub_thread_off();
            for (;;) {
                std::function<void()> fn;
                {
                    std::unique_lock lk(smu);
                    scv.wait(lk, [] { return !sq.empty() || !sq_first.empty(); });
                    auto& q = sq_first.empty() ? sq : sq_first;
                    fn = std::move(q.front());
                    q.pop_front();
                }
#ifdef TRACY_ENABLE
                HT_SCOPE("serial build");
#endif
                run_guarded(fn);
                jobs_notify();
                std::function<void()> between = pipeline_cache_between_builds;
                run_guarded(between);
            }
        }).detach();
        logf("vk: compute pipelines are built one at a time (the game's dispatches before the mesh fallback's)");
    }
    (first ? sq_first : sq).push_back(std::move(fn));
    scv.notify_one();
}
void jobs_notify() {
    std::lock_guard lk(mu);
    done_cv.notify_all();
}
bool jobs_wait(const std::atomic<bool>& flag) {
    std::unique_lock lk(mu);
    // (still queued: run here, now. A draw that must wait for its pipeline waited for every job queued before it, and a new
    // area queues a hundred pipelines: with ten workers at 0.3-2 s a build, frames stopped for 6-12 s, the draw's own build
    // still in the queue; Mako's RX 6600 log, one draw 118 s behind 26 queued jobs. Taken out of the queue under the lock a
    // worker takes jobs under, so it runs once, here or on a worker, and nothing is left queued for it)
    bool ran = false;
    if (!flag.load(std::memory_order_acquire))
        for (auto it = queue.begin(); it != queue.end(); ++it)
            if (it->flag == &flag) {
                std::function<void()> fn = std::move(it->fn);
                queue.erase(it);
                lk.unlock();
                run_guarded(fn);
                pending--;
                jobs_notify();
                lk.lock();
                ran = true;
                break;
            }
    done_cv.wait(lk, [&] { return flag.load(std::memory_order_acquire); });
    return ran;
}
bool jobs_hurry(const std::atomic<bool>& flag) {
    std::lock_guard lk(mu);
    if (flag.load(std::memory_order_acquire)) return false;
    for (auto it = queue.begin(); it != queue.end(); ++it)
        if (it->flag == &flag) {
            if (it != queue.begin()) {
                Entry e = std::move(*it);
                queue.erase(it);
                queue.push_front(std::move(e));
            }
            return true;
        }
    return false;
}
bool jobs_wait_for(const std::atomic<bool>& flag, double ms) {
    if (flag.load(std::memory_order_acquire)) return true;
    if (ms <= 0) return false;
    std::unique_lock lk(mu);
    return done_cv.wait_for(lk, std::chrono::duration<double, std::milli>(ms),
                            [&] { return flag.load(std::memory_order_acquire); });
}
int jobs_pending() {
    return pending.load();
}

} // namespace mkwvk
