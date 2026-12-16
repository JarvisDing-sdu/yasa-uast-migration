// 准确度->现代 C++ 惯用法->位域、布局与非拥有字段

#include <cstddef>

namespace {
struct Header {
    unsigned major : 3;
    unsigned minor : 2;
};

struct Empty {};

struct Widget {
    [[no_unique_address]] Empty e;
    int value;
    int tag;
};

struct Record {
    int first;
    int second;
};
} // namespace

// 位域结构化绑定作为可写左值
int cx_fields_binding_a(int x, int k) {
    Header h{0, 0};
    auto &[major, minor] = h;
    major = unsigned(x);
    minor = unsigned(k);
    return int(h.minor);
}

int cx_fields_binding_b(int x, int k) {
    Header h{0, 0};
    auto &[major, minor] = h;
    major = unsigned(x);
    minor = unsigned(k);
    return int(h.major);
}

// 有限宽度位域截取显式掩码
int cx_fields_mask_a(int x, int k) {
    Header h{unsigned(x) & 7u, unsigned(k) & 3u};
    return int(h.major & 1u);
}

int cx_fields_mask_b(int x, int k) {
    Header h{unsigned(x) & 7u, unsigned(k) & 3u};
    return int(h.major >> 2) + int(h.minor);
}

// no_unique_address 空成员不影响逻辑字段选择
int cx_fields_attribute_a(int x, int k) {
    Widget obj{{}, x, k};
    return obj.value;
}

int cx_fields_attribute_b(int x, int k) {
    Widget obj{{}, x, k};
    return obj.tag;
}

// 字段偏移常量与字段保存的实际数值
int cx_fields_offset_a(int x, int k) {
    Record rec{x, k};
    return int(offsetof(Record, first)) + rec.first;
}

int cx_fields_offset_b(int x, int k) {
    Record rec{x, k};
    return int(offsetof(Record, first)) + rec.second;
}
