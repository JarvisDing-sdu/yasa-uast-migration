// 完整度->模板与泛型->替换失败和类型萃取

#include <type_traits>

namespace {
template <class T, std::enable_if_t<std::is_pointer_v<T>, int> = 0> int select(T p, int) {
    return *p;
}

template <class T, std::enable_if_t<!std::is_pointer_v<T>, int> = 0> int select(T, int b) {
    return b;
}

struct Node {
    int n;
};

struct Leaf {
    int v;
};

template <class T> auto read(T t, int) -> decltype(t.n) {
    return t.n;
}

inline int read(...) {
    return 7;
}

template <class T, class = void> struct Member {
    static int get(T, int k) {
        return k;
    }
};

template <class T> struct Member<T, std::void_t<decltype(T::n)>> {
    static int get(T t, int) {
        return t.n;
    }
};

template <class T> int tag(int a, int b) {
    return std::is_same_v<std::remove_cvref_t<T>, int> ? a : b;
}
} // namespace

// enable_if 筛选指针形参
int cx_sfinae_enable_a(int x, int k) {
    return select(x, k);
}

int cx_sfinae_enable_b(int x, int k) {
    return select(&x, k);
}

// 尾置返回类型替换失败回退到省略参数
int cx_sfinae_trail_a(int x, int k) {
    return read(Node{x}, k);
}

int cx_sfinae_trail_b(int x, int k) {
    return read(Leaf{x}, k);
}

// void_t 检查成员存在并选择偏特化
int cx_sfinae_void_a(int x, int k) {
    return Member<Node>::get({x}, k);
}

int cx_sfinae_void_b(int x, int k) {
    return Member<Leaf>::get({x}, k);
}

// 移除类型限定后进行类型比较
int cx_sfinae_cv_a(int x, int k) {
    return tag<const long &>(x, k);
}

int cx_sfinae_cv_b(int x, int k) {
    return tag<const int &>(x, k);
}
