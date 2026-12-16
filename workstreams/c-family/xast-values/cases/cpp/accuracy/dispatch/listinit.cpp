// 准确度->重载与分派->列表初始化的候选优先级

#include <initializer_list>

namespace {
struct Select {
    int n;

    Select(int a, int) : n(a) {
    }

    Select(std::initializer_list<int> values) : n(*(values.begin() + 1)) {
    }
};

inline int from(Select s) {
    return s.n;
}

struct Config {
    int a;
    int b = a;
};
} // namespace

// 两个参数使用圆括号与花括号选择不同构造函数
int cx_list_ctor_a(int x, int k) {
    return Select(x, k).n;
}

int cx_list_ctor_b(int x, int k) {
    return Select{x, k}.n;
}

// 传参时显式对象与裸列表应用不同重载
int cx_list_arg_a(int x, int k) {
    return from(Select(k, x));
}

int cx_list_arg_b(int x, int k) {
    return from({k, x});
}

// 动态分配使用不同初始化形式
int cx_list_alloc_a(int x, int k) {
    auto p = new Select(x, k);
    int n = p->n;
    delete p;
    return n;
}

int cx_list_alloc_b(int x, int k) {
    auto p = new Select{x, k};
    int n = p->n;
    delete p;
    return n;
}

// 指定初始化时显式值覆盖成员默认值
int cx_list_field_a(int x, int k) {
    return Config{.a = x, .b = k}.b;
}

int cx_list_field_b(int x, int k) {
    return Config{.a = x}.b + k;
}
