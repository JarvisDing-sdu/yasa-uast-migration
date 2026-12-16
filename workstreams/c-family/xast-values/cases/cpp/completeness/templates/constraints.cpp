// 完整度->模板与泛型->concept 和 requires

#include <concepts>

namespace {
struct A {
    int value;
};

struct B {
    int other;
};
template <class T>
concept HasValue = requires(const T &t) {
    { t.value } -> std::convertible_to<int>;
};

template <class T> int value_or(const T &, int k) {
    return k;
}

template <HasValue T> int value_or(const T &a, int) {
    return a.value;
}

template <class T> int branch(T t, int k) {
    if constexpr (requires { t.value; })
        return t.value;
    else
        return k;
}

template <class T>
    requires std::integral<T>
int pick(T a, int) {
    return static_cast<int>(a);
}

template <class T>
    requires std::floating_point<T>
int pick(T, int k) {
    return k;
}

inline int route(std::signed_integral auto a, int) {
    return int(a);
}

inline int route(std::unsigned_integral auto, int b) {
    return b;
}
} // namespace

// 满足成员约束的模板重载优先
int cx_concept_overload_a(int x, int k) {
    return value_or(A{x}, k);
}

int cx_concept_overload_b(int x, int k) {
    return value_or(B{x}, k);
}

// requires 表达式控制编译期分支
int cx_concept_local_a(int x, int k) {
    return branch(B{x}, k);
}

int cx_concept_local_b(int x, int k) {
    return branch(A{x}, k);
}

// requires 子句按整型或浮点选重载
int cx_concept_clause_a(int x, int k) {
    return pick(x, k);
}

int cx_concept_clause_b(int x, int k) {
    return pick(double(x), k);
}

// 受约束的 auto 占位形参按符号分派
int cx_concept_auto_a(int x, int k) {
    return route(unsigned(x), k);
}

int cx_concept_auto_b(int x, int k) {
    return route(x, k);
}
