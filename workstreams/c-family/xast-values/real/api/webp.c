#include <webp/encode.h>
#include <webp/decode.h>

int observe(int x, int k, int out[4]) {
    int width = x + 1, height = k + 1;
    uint8_t pixels[32];
    for (int i = 0; i < 8; ++i) {
        pixels[4 * i] = (uint8_t)(x + 3);
        pixels[4 * i + 1] = (uint8_t)(k + 4);
        pixels[4 * i + 2] = 0;
        pixels[4 * i + 3] = 255;
    }
    uint8_t *packed = NULL;
    size_t bytes = WebPEncodeLosslessRGBA(pixels, width, height, 4 * width, &packed);
    if (!bytes)
        return 1;
    int w = 0, h = 0;
    uint8_t *rgba = WebPDecodeRGBA(packed, bytes, &w, &h);
    WebPFree(packed);
    if (!rgba)
        return 2;
    out[0] = rgba[1];
    out[1] = rgba[0];
    out[2] = w;
    out[3] = h;
    WebPFree(rgba);
    return 0;
}
