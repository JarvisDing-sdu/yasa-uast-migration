// 准确度->组合场景->内存中字段分解

#include <array>
#include <string_view>
#include <charconv>

namespace {
struct Fields {
    int a, b;
};

inline Fields split(std::string_view v) {
    Fields p{};
    auto pos = v.find(':');
    if (pos == std::string_view::npos)
        return p;
    auto r = std::from_chars(v.data(), v.data() + pos, p.a);
    if (r.ec != std::errc{})
        return {};
    auto second = std::from_chars(v.data() + pos + 1, v.data() + v.size(), p.b);
    if (second.ec != std::errc{})
        return {};
    return p;
}
} // namespace

// 分隔符两侧分别转换为数值
int cx_parse_tokens_a(int x, int k) {
    char a[] = {char('0' + x), ':', char('0' + k)};
    [[maybe_unused]] auto p = split({a, 3});
    return p.b;
}

int cx_parse_tokens_b(int x, int k) {
    char a[] = {char('0' + x), ':', char('0' + k)};
    [[maybe_unused]] auto p = split({a, 3});
    return p.a;
}

// 两个字段相同导致差值归零
int cx_parse_duplicate_a(int x, int k) {
    char a[] = {char('0' + x), ':', char('0' + x)};
    [[maybe_unused]] auto p = split({a, 3});
    return p.a + p.b + k;
}

int cx_parse_duplicate_b(int x, int k) {
    char a[] = {char('0' + x), ':', char('0' + x)};
    [[maybe_unused]] auto p = split({a, 3});
    return p.a - p.b + k;
}

// 同一内存中不同起点的字段视图
int cx_parse_slice_a(int x, int k) {
    char a[] = {char('0' + x), ':', char('0' + k), ':', '4'};
    [[maybe_unused]] auto p = split({a, 3});
    auto q = split({a + 2, 3});
    return q.a + p.b;
}

int cx_parse_slice_b(int x, int k) {
    char a[] = {char('0' + x), ':', char('0' + k), ':', '4'};
    [[maybe_unused]] auto p = split({a, 3});
    auto q = split({a + 2, 3});
    return p.a + q.b;
}

// 完整分隔符和缺失分隔符分支
int cx_parse_fallback_a(int x, int k) {
    char a[] = {char('0' + x), ':', char('0' + k)};
    [[maybe_unused]] auto p = split({a, 3});
    [[maybe_unused]] auto q = split({a, 1});
    return q.a;
}

int cx_parse_fallback_b(int x, int k) {
    char a[] = {char('0' + x), ':', char('0' + k)};
    [[maybe_unused]] auto p = split({a, 3});
    [[maybe_unused]] auto q = split({a, 1});
    return p.a;
}
