// 准确度->组合场景->图像行跨度与视图

#include <array>
#include <span>

namespace {
struct Plane {
    std::array<int, 6> pixels{};

    std::span<int> row(int r) {
        return std::span{pixels}.subspan(3 * r, 2);
    }
};
} // namespace

// 带填充的两行图像与实际列
int cx_image_pitch_a(int x, int k) {
    Plane p;
    p.row(k)[1] = x;
    return p.pixels[3 * k + 1];
}

int cx_image_pitch_b(int x, int k) {
    Plane p;
    p.row(k)[1] = x;
    return p.pixels[3 * k + 2];
}

// 图像值拷贝与行视图写回
int cx_image_copy_a(int x, int k) {
    Plane first;
    first.row(0)[0] = x;
    [[maybe_unused]] auto copy = first;
    auto view = first.row(0);
    view[0] = k;
    return first.row(0)[0];
}

int cx_image_copy_b(int x, int k) {
    Plane first;
    first.row(0)[0] = x;
    [[maybe_unused]] auto copy = first;
    auto view = first.row(0);
    view[0] = k;
    return copy.row(0)[0];
}

// 不同区域上的视图共享同一底层数组
int cx_image_split_a(int x, int k) {
    Plane p;
    auto left = p.row(0);
    auto right = p.row(1);
    left[k] = x;
    right[k] = k;
    return right[k];
}

int cx_image_split_b(int x, int k) {
    Plane p;
    auto left = p.row(0);
    auto right = p.row(1);
    left[k] = x;
    right[k] = k;
    return left[k];
}

// 图像行末填充不参与可见像素求和
int cx_image_padding_a(int x, int k) {
    Plane p;
    p.pixels[2] = x;
    p.row(0)[0] = k;
    int sum = 0;
    for (int n : p.row(0))
        sum += n;
    return sum;
}

int cx_image_padding_b(int x, int k) {
    Plane p;
    p.pixels[2] = x;
    p.row(0)[0] = k;
    int sum = 0;
    for (int n : p.row(0))
        sum += n;
    return sum + p.pixels[2];
}
