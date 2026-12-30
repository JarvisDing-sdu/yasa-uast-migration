// 完整度->闭包与回调->可调用对象和类型擦除

#include <functional>
#include <utility>

namespace {
struct Add {
    int offset;

    int operator()(int n) const {
        return n + offset;
    }
};

inline int relay(const std::function<int(int)> &f, int v) {
    return f(v);
}

inline int plain(int v) {
    return v + 1;
}
} // namespace

// 函数对象的数据成员参与调用
int cx_functor_state_a(int x, int k) {
    [[maybe_unused]] Add first{x}, second{k};
    return first(k);
}

int cx_functor_state_b(int x, int k) {
    [[maybe_unused]] Add first{x}, second{k};
    return second(k);
}

// std::function 先复制再替换目标
int cx_function_assign_a(int x, int k) {
    std::function<int(int)> f = Add{x};
    auto old = f;
    f = plain;
    return relay(f, k);
}

int cx_function_assign_b(int x, int k) {
    std::function<int(int)> f = Add{x};
    auto old = f;
    f = plain;
    return relay(old, k);
}

// 闭包通过函数包装器传递跨函数调用
int cx_function_capture_a(int x, int k) {
    std::function<int(int)> f = [x](int n) { return x + n; };
    return relay(plain, k);
}

int cx_function_capture_b(int x, int k) {
    std::function<int(int)> f = [x](int n) { return x + n; };
    return relay(f, k);
}

// 函数包装器中保存引用或保存副本
int cx_function_ref_a(int x, int k) {
    Add obj{x};
    std::function<int(int)> a = obj, b = std::ref(obj);
    obj.offset = k;
    return b(k);
}

int cx_function_ref_b(int x, int k) {
    Add obj{x};
    std::function<int(int)> a = obj, b = std::ref(obj);
    obj.offset = k;
    return a(k);
}
