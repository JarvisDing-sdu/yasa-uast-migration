// 准确度->数值与标准库->时间单位和持续时间

#include <chrono>
using namespace std::chrono;

// 整秒截断保留粗粒度部分
int cx_time_cast_a(int x, int k) {
    auto time = seconds(k) + milliseconds(100 * x);
    return int(duration_cast<milliseconds>(time).count());
}

int cx_time_cast_b(int x, int k) {
    auto time = seconds(k) + milliseconds(100 * x);
    return int(duration_cast<seconds>(time).count());
}

// 时间点相减和初始偏移
int cx_time_point_a(int x, int k) {
    using Stamp = time_point<steady_clock, seconds>;
    auto t = Stamp(seconds(x));
    auto u = t + seconds(k);
    return int((u - t).count());
}

int cx_time_point_b(int x, int k) {
    using Stamp = time_point<steady_clock, seconds>;
    auto t = Stamp(seconds(x));
    auto u = t + seconds(k);
    return int(u.time_since_epoch().count());
}

// 持续时间向下和向上取整
int cx_time_floor_a(int x, int k) {
    auto v = milliseconds(100 * x + 1000 * k);
    return int(ceil<seconds>(v).count());
}

int cx_time_floor_b(int x, int k) {
    auto v = milliseconds(100 * x + 1000 * k);
    return int(floor<seconds>(v).count());
}

// 标准时长字面量参与混合单位运算
int cx_time_literals_a(int x, int k) {
    auto v = x * 1s + k * 1ms;
    return int((v % 1s).count());
}

int cx_time_literals_b(int x, int k) {
    auto v = x * 1s + k * 1ms;
    return int(v.count());
}
