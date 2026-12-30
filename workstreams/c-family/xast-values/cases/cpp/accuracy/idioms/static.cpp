// 准确度->现代 C++ 惯用法->局部静态与模板静态状态

namespace {
template <class T> struct Cache {
    static inline int slot = 0;
};

[[maybe_unused]] constinit int base = 0;
[[maybe_unused]] thread_local int local_cell = 0;

inline int &singleton() {
    static int cell = 0;
    return cell;
}
} // namespace

// 类模板各实例拥有独立静态成员
int cx_state_template_a(int x, int k) {
    Cache<int>::slot = x;
    Cache<long>::slot = k;
    return Cache<int>::slot;
}

int cx_state_template_b(int x, int k) {
    Cache<int>::slot = x;
    Cache<long>::slot = k;
    return Cache<long>::slot;
}

// constinit 变量仍可在运行时重新赋值
int cx_state_constinit_a(int x, int k) {
    base = x;
    [[maybe_unused]] int before = base;
    base = k;
    return base;
}

int cx_state_constinit_b(int x, int k) {
    base = x;
    [[maybe_unused]] int before = base;
    base = k;
    return before;
}

// 单线程下线程局部对象与普通全局量隔离
int cx_state_thread_a(int x, int k) {
    base = k;
    local_cell = x;
    return base;
}

int cx_state_thread_b(int x, int k) {
    base = k;
    local_cell = x;
    return local_cell;
}

// 函数静态对象按引用返回并重复访问
int cx_state_function_a(int x, int k) {
    singleton() = x;
    [[maybe_unused]] int saved = singleton();
    singleton() = k;
    return singleton();
}

int cx_state_function_b(int x, int k) {
    singleton() = x;
    [[maybe_unused]] int saved = singleton();
    singleton() = k;
    return saved;
}
