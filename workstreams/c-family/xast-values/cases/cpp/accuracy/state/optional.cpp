// 准确度->状态与类型->可选值和空状态

#include <optional>

// value_or 只在空状态采用备用值
int cx_opt_default_a(int x, int k) {
    [[maybe_unused]] std::optional<int> full{k}, empty;
    return full.value_or(x);
}

int cx_opt_default_b(int x, int k) {
    [[maybe_unused]] std::optional<int> full{k}, empty;
    return empty.value_or(x);
}

// reset 前的快照与之后的空状态
int cx_opt_reset_a(int x, int k) {
    std::optional<int> a{x};
    [[maybe_unused]] auto saved = a;
    a.reset();
    return a.value_or(k);
}

int cx_opt_reset_b(int x, int k) {
    std::optional<int> a{x};
    [[maybe_unused]] auto saved = a;
    a.reset();
    return saved.value_or(k);
}

// emplace 返回新对象引用
int cx_opt_emplace_a(int x, int k) {
    std::optional<int> a;
    auto &v = a.emplace(k);
    [[maybe_unused]] int snap = v;
    v = x;
    return a.value();
}

int cx_opt_emplace_b(int x, int k) {
    std::optional<int> a;
    auto &v = a.emplace(k);
    [[maybe_unused]] int snap = v;
    v = x;
    return snap;
}

// 外层有值不代表内层可选值存在
int cx_opt_nested_a(int x, int k) {
    std::optional<std::optional<int>> o{std::in_place};
    return o.has_value() ? k : x;
}

int cx_opt_nested_b(int x, int k) {
    (void)k;
    std::optional<std::optional<int>> o{std::in_place};
    return o->value_or(x);
}
