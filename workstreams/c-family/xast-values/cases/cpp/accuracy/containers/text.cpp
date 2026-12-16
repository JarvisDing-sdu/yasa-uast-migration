// 准确度->容器与迭代器->字符串对象与非拥有视图

#include <string>
#include <string_view>

// string_view 引用原字符串中的字符
int cx_text_view_a(int x, int k) {
    std::string s = "ab";
    [[maybe_unused]] std::string_view v = s;
    std::string copy = s;
    s[0] = char(48 + x);
    return copy[0] + k;
}

int cx_text_view_b(int x, int k) {
    std::string s = "ab";
    [[maybe_unused]] std::string_view v = s;
    std::string copy = s;
    s[0] = char(48 + x);
    return v[0] + k;
}

// substr 建立独立字符串副本
int cx_text_sub_a(int x, int k) {
    std::string s(3, char(48 + x));
    auto snap = s.substr(1, 1);
    s[1] = char(48 + k);
    return s.at(1);
}

int cx_text_sub_b(int x, int k) {
    std::string s(3, char(48 + x));
    auto snap = s.substr(1, 1);
    s[1] = char(48 + k);
    return snap.front();
}

// 视图移除前缀只调整起点
int cx_text_prefix_a(int x, int k) {
    char a[] = {char(48 + x), char(48 + k)};
    std::string_view v(a, 2);
    [[maybe_unused]] auto old = v;
    v.remove_prefix(1);
    return v.front();
}

int cx_text_prefix_b(int x, int k) {
    char a[] = {char(48 + x), char(48 + k)};
    std::string_view v(a, 2);
    [[maybe_unused]] auto old = v;
    v.remove_prefix(1);
    return old.front();
}

// 插入字符后的位置与长度
int cx_text_insert_a(int x, int k) {
    std::string s(1, char(48 + k));
    s.insert(s.begin(), char(48 + x));
    return int(s.size());
}

int cx_text_insert_b(int x, int k) {
    std::string s(1, char(48 + k));
    s.insert(s.begin(), char(48 + x));
    return int(s[0]);
}
