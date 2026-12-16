// 准确度->引用与别名->span 与数组视图

#include <array>
#include <span>

// span 子视图与原数组共享存储
int cx_view_sub_a(int x, int k) {
    int buf[] = {k, k, k};
    auto part = std::span{buf}.subspan<1, 2>();
    part[0] = x;
    return buf[1];
}

int cx_view_sub_b(int x, int k) {
    int buf[] = {k, k, k};
    auto part = std::span{buf}.subspan<1, 2>();
    part[0] = x;
    return buf[0];
}

// 动态跨度和末端切片
int cx_view_last_a(int x, int k) {
    std::array<int, 3> a{k, k, x};
    std::span<const int> s = a;
    return s.first(1).front();
}

int cx_view_last_b(int x, int k) {
    std::array<int, 3> a{k, k, x};
    std::span<const int> s = a;
    return s.last(1).front();
}

// 视图重绑定不复制旧内容
int cx_view_assign_a(int x, int k) {
    int a[] = {x, k};
    int b[] = {k, x};
    std::span<int> s = a;
    s = b;
    return s[0] + a[1];
}

int cx_view_assign_b(int x, int k) {
    int a[] = {x, k};
    int b[] = {k, x};
    std::span<int> s = a;
    s = b;
    return s[1] + a[0];
}

// 部分重叠的两个切片分别读取
int cx_view_overlap_a(int x, int k) {
    int p[3] = {k, k, k};
    std::span<int> all{p};
    auto a = all.first(2);
    auto b = all.last(2);
    a[1] = x;
    return b.back();
}

int cx_view_overlap_b(int x, int k) {
    int p[3] = {k, k, k};
    std::span<int> all{p};
    auto a = all.first(2);
    auto b = all.last(2);
    a[1] = x;
    return b.front();
}
