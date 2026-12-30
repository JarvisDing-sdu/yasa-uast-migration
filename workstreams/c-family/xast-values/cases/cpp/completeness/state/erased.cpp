// 完整度->状态与类型->any、类型信息和枚举

#include <any>
#include <typeinfo>

namespace {
enum class Color : int { red = 0, green = 1, blue = 2, white = 3 };
}

// any_cast 指针形式匹配底层类型
int cx_any_get_a(int x, int k) {
    std::any a = x;
    [[maybe_unused]] int *p = std::any_cast<int>(&a);
    [[maybe_unused]] long *q = std::any_cast<long>(&a);
    return q ? int(*q) : k;
}

int cx_any_get_b(int x, int k) {
    std::any a = x;
    [[maybe_unused]] int *p = std::any_cast<int>(&a);
    [[maybe_unused]] long *q = std::any_cast<long>(&a);
    return p ? *p : k;
}

// 类型擦除对象按值复制后独立更新
int cx_any_copy_a(int x, int k) {
    std::any a = x;
    std::any b = a;
    std::any_cast<int &>(a) = k;
    return std::any_cast<int>(a);
}

int cx_any_copy_b(int x, int k) {
    std::any a = x;
    std::any b = a;
    std::any_cast<int &>(a) = k;
    return std::any_cast<int>(b);
}

// 动态存储的值与其类型标识
int cx_any_type_a(int x, int k) {
    std::any a = x;
    return std::any_cast<int>(a) + k;
}

int cx_any_type_b(int x, int k) {
    std::any a = x;
    return int(a.type() == typeid(int)) + k;
}

// 有作用域枚举转底层类型
int cx_enum_class_a(int x, int k) {
    [[maybe_unused]] Color c = static_cast<Color>(x);
    return int(c) + k;
}

int cx_enum_class_b(int x, int k) {
    [[maybe_unused]] Color c = static_cast<Color>(x);
    return int(Color::green) + k;
}
