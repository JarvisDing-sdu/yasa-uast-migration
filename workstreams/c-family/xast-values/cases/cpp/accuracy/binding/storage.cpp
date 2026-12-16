// 准确度->引用与别名->独占所有权与数组对象

#include <memory>
#include <utility>

// 独占指针解引用与局部快照
int cx_owner_local_a(int x, int k) {
    auto p = std::make_unique<int>(x);
    [[maybe_unused]] int a = *p;
    *p = k;
    return a + *p;
}

int cx_owner_local_b(int x, int k) {
    auto p = std::make_unique<int>(x);
    [[maybe_unused]] int a = *p;
    *p = k;
    return *p + k;
}

// 独占所有权转移后通过新所有者读取
int cx_owner_move_a(int x, int k) {
    (void)k;
    auto a = std::make_unique<int>(x);
    auto b = std::move(a);
    return *b;
}

int cx_owner_move_b(int x, int k) {
    auto a = std::make_unique<int>(x);
    auto b = std::move(a);
    return a ? *a : k;
}

// 重置独占指针前后值隔离
int cx_owner_reset_a(int x, int k) {
    auto p = std::make_unique<int>(x);
    [[maybe_unused]] int a = *p;
    p.reset(new int(k));
    return a + *p;
}

int cx_owner_reset_b(int x, int k) {
    auto p = std::make_unique<int>(x);
    [[maybe_unused]] int a = *p;
    p.reset(new int(k));
    return *p + k;
}

// 数组独占指针下标访问
int cx_owner_array_a(int x, int k) {
    auto values = std::make_unique<int[]>(3);
    values[k] = x;
    return values[2];
}

int cx_owner_array_b(int x, int k) {
    auto values = std::make_unique<int[]>(3);
    values[k] = x;
    return values[k];
}
