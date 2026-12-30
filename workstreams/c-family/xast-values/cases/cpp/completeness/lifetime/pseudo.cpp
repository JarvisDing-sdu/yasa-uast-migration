// 完整度->构造与生存期->伪析构与显式重建

#include <new>
#include <cstddef>

namespace {
template <class T> T replace_in_slot(T first, T second, bool early) {
    alignas(T) std::byte buffer[sizeof(T)];
    T *p = ::new (static_cast<void *>(buffer)) T(first);
    T old = *p;
    p->~T();
    T *next = ::new (static_cast<void *>(buffer)) T(second);
    T last = *next;
    next->~T();
    return early ? old : last;
}

struct Val {
    int n;
};

using Number = int;
} // namespace

// 同一存储连续放置整数并保留前一次的副本
int cx_pseudo_old_a(int x, int k) {
    return replace_in_slot(x, k, true);
}

int cx_pseudo_old_b(int x, int k) {
    return replace_in_slot(x, k, false);
}

// 模板替换为记录类型后的显式析构
int cx_pseudo_record_a(int x, int k) {
    return replace_in_slot(Val{k}, Val{x}, true).n;
}

int cx_pseudo_record_b(int x, int k) {
    return replace_in_slot(Val{k}, Val{x}, false).n;
}

// 标量伪析构后的读取仅使用新对象或旧副本
int cx_pseudo_scalar_a(int x, int k) {
    alignas(int) std::byte b[sizeof(int)];
    auto p = ::new (static_cast<void *>(b)) int(x);
    int snapshot = *p;
    (void)snapshot;
    p->~Number();
    auto q = ::new (static_cast<void *>(b)) int(k);
    int n = *q;
    q->~Number();
    return snapshot + n;
}

int cx_pseudo_scalar_b(int x, int k) {
    alignas(int) std::byte b[sizeof(int)];
    auto p = ::new (static_cast<void *>(b)) int(x);
    int snapshot = *p;
    (void)snapshot;
    p->~Number();
    auto q = ::new (static_cast<void *>(b)) int(k);
    int n = *q;
    q->~Number();
    return n;
}

// 两次重建选择不同的初始内容
int cx_pseudo_scope_a(int x, int k) {
    return replace_in_slot(replace_in_slot(x, k, true), k, false);
}

int cx_pseudo_scope_b(int x, int k) {
    return replace_in_slot(replace_in_slot(x, k, true), k, true);
}
