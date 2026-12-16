// 准确度->组合场景->像素通道和裁剪

typedef struct {
    unsigned char r, g, b;
} Pixel;

static inline int clamp_value(int v) {
    return v > 3 ? 3 : (v < 0 ? 0 : v);
}

static inline int mix(int left, int right, int weight) {
    return (left * weight + right * (4 - weight)) / 4;
}

static inline Pixel flip(Pixel p) {
    return (Pixel){p.b, p.g, p.r};
}

// 交换红蓝通道后提取分量
int pixel_channel_a(int x, int k) {
    Pixel p = flip((Pixel){(unsigned char)x, 0, (unsigned char)k});
    return p.r;
}

int pixel_channel_b(int x, int k) {
    Pixel p = flip((Pixel){(unsigned char)x, 0, (unsigned char)k});
    return p.b;
}

// 饱和上界使数值合并
int pixel_clamp_a(int x, int k) {
    return clamp_value(x + k);
}

int pixel_clamp_b(int x, int k) {
    return clamp_value(x + k + 3);
}

// 加权混合的零权重与非零权重
int pixel_blend_a(int x, int k) {
    return mix(x, k, 3);
}

int pixel_blend_b(int x, int k) {
    return mix(x, k, 0);
}

// 调色板不同通道的内容一致性
int pixel_palette_a(int x, int k) {
    Pixel palette[4] = {{0, 1, 0}, {1, 1, 0}, {2, 1, 0}, {3, 1, 0}};
    return palette[x].g + k;
}

int pixel_palette_b(int x, int k) {
    Pixel palette[4] = {{0, 1, 0}, {1, 1, 0}, {2, 1, 0}, {3, 1, 0}};
    return palette[x].r + k;
}
