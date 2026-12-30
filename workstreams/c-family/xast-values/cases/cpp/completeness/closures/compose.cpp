// 完整度->闭包与回调->高阶函数组合

#include <functional>

namespace {
template <class F, class G> auto combine(F f, G g) {
    return [f, g](int t) { return g(f(t)); };
}

template <class... F> struct Overloads : F... {
    using F::operator()...;
};
template <class... F> Overloads(F...) -> Overloads<F...>;
} // namespace

// 高阶函数组合次序改变输入贡献
int cx_compose_order_a(int x, int k) {
    auto add = [x](int n) { return n + x; };
    auto fixed = [k](int) { return k; };
    return combine(add, fixed)(k);
}

int cx_compose_order_b(int x, int k) {
    auto add = [x](int n) { return n + x; };
    auto fixed = [k](int) { return k; };
    return combine(fixed, add)(k);
}

// 多个 lambda 组合为重载集
int cx_compose_overload_a(int x, int k) {
    auto f = Overloads{[x](int v) { return v + x; }, [k](long v) { return int(v) + k; }};
    return f(0L);
}

int cx_compose_overload_b(int x, int k) {
    auto f = Overloads{[x](int v) { return v + x; }, [k](long v) { return int(v) + k; }};
    return f(0);
}

// 显式 self 参数实现递归闭包
int cx_compose_recursive_a(int x, int k) {
    auto sum = [](auto self, int n, int v) -> int { return n ? self(self, n - 1, v) + v : 0; };
    return sum(sum, k + 1, x);
}

int cx_compose_recursive_b(int x, int k) {
    auto sum = [](auto self, int n, int v) -> int { return n ? self(self, n - 1, v) + v : 0; };
    return sum(sum, 0, x) + k;
}

// bind_front 固定实参顺序
int cx_compose_bind_front_a(int x, int k) {
    auto left = [](int a, int) { return a; };
    [[maybe_unused]] auto f = std::bind_front(left, x);
    [[maybe_unused]] auto g = std::bind_front(left, k);
    return g(x);
}

int cx_compose_bind_front_b(int x, int k) {
    auto left = [](int a, int) { return a; };
    [[maybe_unused]] auto f = std::bind_front(left, x);
    [[maybe_unused]] auto g = std::bind_front(left, k);
    return f(k);
}
