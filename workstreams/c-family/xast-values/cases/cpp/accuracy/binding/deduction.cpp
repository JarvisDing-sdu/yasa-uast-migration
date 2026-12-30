// 准确度->引用与别名->auto 和 decltype 推导

namespace {
struct Item {
    int value;
};

template <class T> decltype(auto) view(T &s) {
    return (s.value);
}

template <class T> decltype(auto) get(T &s) {
    return s.value;
}
} // namespace

// auto 拷贝与 auto 引用
int cx_ded_auto_a(int x, int k) {
    int a = x;
    [[maybe_unused]] auto copy = a;
    auto &ref = a;
    ref = k;
    return ref * 2;
}

int cx_ded_auto_b(int x, int k) {
    int a = x;
    [[maybe_unused]] auto copy = a;
    auto &ref = a;
    ref = k;
    return copy + ref;
}

// decltype 成员表达式的括号改变结果
int cx_ded_parens_a(int x, int k) {
    Item s{x};
    [[maybe_unused]] decltype(s.value) copy = s.value;
    decltype((s.value)) ref = s.value;
    s.value = k;
    return ref + s.value;
}

int cx_ded_parens_b(int x, int k) {
    Item s{x};
    [[maybe_unused]] decltype(s.value) copy = s.value;
    decltype((s.value)) ref = s.value;
    s.value = k;
    return ref + copy;
}

// decltype(auto) 函数返回对象或引用
int cx_ded_return_a(int x, int k) {
    Item s{x};
    [[maybe_unused]] decltype(auto) from_value = get(s);
    decltype(auto) from_ref = view(s);
    s.value = k;
    return from_value + from_ref;
}

int cx_ded_return_b(int x, int k) {
    Item s{x};
    [[maybe_unused]] decltype(auto) from_value = get(s);
    decltype(auto) from_ref = view(s);
    s.value = k;
    return from_ref + s.value;
}

// auto 双引用绑定左值与纯右值
int cx_ded_forward_a(int x, int k) {
    int a = x;
    auto &&l = a;
    [[maybe_unused]] auto &&r = int(a);
    l = k;
    return r + l;
}

int cx_ded_forward_b(int x, int k) {
    int a = x;
    auto &&l = a;
    [[maybe_unused]] auto &&r = int(a);
    l = k;
    return l + a;
}
