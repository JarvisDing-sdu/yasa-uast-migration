// 完整度->跨文件与预处理->对象工厂与回调形式

#include "bridge.hpp"

// 工厂返回抽象引用再虚调用
int cx_link_factory_a(int x, int k) {
    cross::Row r{x, k};
    return cross::choose(true).pick(r);
}

int cx_link_factory_b(int x, int k) {
    cross::Row r{x, k};
    return cross::choose(false).pick(r);
}

// 跨单元多层调用沿用动态类型
int cx_link_multi_a(int x, int k) {
    cross::Row r{x, k};
    [[maybe_unused]] const auto &op = cross::choose(k != 0);
    return cross::send(cross::choose(false), r);
}

int cx_link_multi_b(int x, int k) {
    cross::Row r{x, k};
    [[maybe_unused]] const auto &op = cross::choose(k != 0);
    return cross::send(op, r);
}

// 工厂返回函数指针再读取结构体字段
int cx_link_reader_a(int x, int k) {
    cross::Row r{x, k};
    [[maybe_unused]] auto a = cross::select_reader(true);
    [[maybe_unused]] auto b = cross::select_reader(false);
    return a(r);
}

int cx_link_reader_b(int x, int k) {
    cross::Row r{x, k};
    [[maybe_unused]] auto a = cross::select_reader(true);
    [[maybe_unused]] auto b = cross::select_reader(false);
    return b(r);
}

// 外部定义的构造函数和运算符链
int cx_link_score_a(int x, int k) {
    cross::Score a(x), b(k);
    return (a + b).get();
}

int cx_link_score_b(int x, int k) {
    cross::Score a(x), b(k);
    return (b + b).get();
}
