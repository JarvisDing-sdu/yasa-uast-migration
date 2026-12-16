// 完整度->数值与标准库->字符转换和流状态

#include <charconv>
#include <string>
#include <sstream>

// to_chars 写入数字与返回末端指针
int cx_char_to_a(int x, int k) {
    char text[8] = {};
    auto result = std::to_chars(text, text + 8, 10 * k + x);
    return int(result.ptr[-1] - 48);
}

int cx_char_to_b(int x, int k) {
    char text[8] = {};
    auto result = std::to_chars(text, text + 8, 10 * k + x);
    return int(result.ptr - text);
}

// from_chars 只解析分隔符前的字段
int cx_char_from_a(int x, int k) {
    char s[] = {char('0' + x), ':', char('0' + k)};
    int v = 0;
    [[maybe_unused]] auto r = std::from_chars(s, s + 3, v);
    return int(r.ptr - s);
}

int cx_char_from_b(int x, int k) {
    char s[] = {char('0' + x), ':', char('0' + k)};
    int v = 0;
    [[maybe_unused]] auto r = std::from_chars(s, s + 3, v);
    return v;
}

// 字符串流依次写入和读取两个整数
int cx_stream_round_a(int x, int k) {
    std::stringstream stream;
    stream << x << ' ' << k;
    int first = 0, second = 0;
    stream >> first >> second;
    return second;
}

int cx_stream_round_b(int x, int k) {
    std::stringstream stream;
    stream << x << ' ' << k;
    int first = 0, second = 0;
    stream >> first >> second;
    return first;
}

// 整数转字符串后读取字符与长度
int cx_number_text_a(int x, int k) {
    std::string s = std::to_string(100 + x + k);
    return int(s.size());
}

int cx_number_text_b(int x, int k) {
    std::string s = std::to_string(100 + x + k);
    return int(s.back());
}
