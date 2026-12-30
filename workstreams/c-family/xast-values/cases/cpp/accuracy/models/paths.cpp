// 准确度->组合场景->分支和路径相关性

#include <optional>

// if 初始化对象在 else 内仍然有效
int cx_path_ifinit_a(int x, int k) {
    if (auto o = std::optional<int>(x); k)
        return *o;
    else
        return k;
}

int cx_path_ifinit_b(int x, int k) {
    if (auto o = std::optional<int>(x); k)
        return k;
    else
        return int(o.has_value());
}

// 相同判定重复出现时的不可达分支
int cx_path_equal_a(int x, int k) {
    int n = k;
    if (k)
        n = x;
    if (!k)
        n = k;
    return n;
}

int cx_path_equal_b(int x, int k) {
    int n = k;
    if (k)
        n = x;
    if (k)
        n = k;
    return n;
}

// switch 初始化器和显式 fallthrough
int cx_path_switch_a(int x, int k) {
    int n = 0;
    switch (int v = x; k) {
    case 0:
        n = v;
        [[fallthrough]];
    default:
        n += k;
    }
    return n;
}

int cx_path_switch_b(int x, int k) {
    int n = 0;
    switch (int v = x; k) {
    case 0:
        n = v;
        [[fallthrough]];
    default:
        n = k;
    }
    return n;
}

// 提前退出避免后续覆盖
int cx_path_exit_a(int x, int k) {
    int v = x;
    if (k)
        v = k;
    else
        v = 1;
    return v;
}

int cx_path_exit_b(int x, int k) {
    int v = x;
    if (k)
        return v;
    v = k;
    return v;
}
