#include <coroutine>
struct Stream {
  struct promise_type {
    Stream get_return_object();
    std::suspend_never initial_suspend();
    std::suspend_always final_suspend() noexcept;
    std::suspend_always yield_value(int);
    void return_void();
    void unhandled_exception();
  };
};
struct Task {
  struct promise_type {
    Task get_return_object();
    std::suspend_never initial_suspend();
    std::suspend_always final_suspend() noexcept;
    void return_value(int);
    void unhandled_exception();
  };
};
int item(int);
void record(int);
std::suspend_never pause_for(int);
Stream run(int n) {
  if (n) co_yield item(n);
  co_await pause_for(n);
  record(n);
  co_return;
}
Task last(int n) {
  co_return item(n);
}
Stream declaration(int);
int ordinary(int n) { return item(n); }
