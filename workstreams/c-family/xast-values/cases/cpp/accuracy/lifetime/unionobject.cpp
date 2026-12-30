// 准确度->构造与生存期->联合体活动成员的转换

#include <memory>

namespace {
struct Tagged {
    int n;
};

union Slot {
    int number;
    Tagged record;
};

inline int rebind(Slot &s, int n) {
    int old = s.number;
    std::destroy_at(&s.number);
    std::construct_at(&s.record, Tagged{n});
    return old;
}
} // namespace

// 切换活动成员前保留数值副本
int cx_union_old_a(int x, int k) {
    Slot s{.number = x};
    int saved = rebind(s, k);
    (void)saved;
    return s.record.n;
}

int cx_union_old_b(int x, int k) {
    Slot s{.number = x};
    int saved = rebind(s, k);
    (void)saved;
    return saved + s.record.n;
}

// 使用构造结果而非旧成员读取新内容
int cx_union_rebuild_a(int x, int k) {
    Slot u{.number = k};
    int saved = rebind(u, x);
    (void)saved;
    return saved;
}

int cx_union_rebuild_b(int x, int k) {
    Slot u{.number = k};
    int saved = rebind(u, x);
    (void)saved;
    return u.record.n + saved;
}

// 第二次改变活动成员前保留第一次的副本
int cx_union_twice_a(int x, int k) {
    Slot s{.number = k};
    rebind(s, x);
    auto copy = s.record;
    (void)copy;
    std::destroy_at(&s.record);
    std::construct_at(&s.number, k);
    return s.number;
}

int cx_union_twice_b(int x, int k) {
    Slot s{.number = k};
    rebind(s, x);
    auto copy = s.record;
    (void)copy;
    std::destroy_at(&s.record);
    std::construct_at(&s.number, k);
    return copy.n + s.number;
}

// 平凡联合体复制各自保留活动成员值
int cx_union_copy_a(int x, int k) {
    Slot a{.number = x};
    Slot b = a;
    rebind(a, k);
    (void)b;
    return b.number + a.record.n;
}

int cx_union_copy_b(int x, int k) {
    Slot a{.number = x};
    Slot b = a;
    rebind(a, k);
    (void)b;
    return a.record.n;
}
