#include <png.h>

int observe(int x, int k, int out[4]) {
    png_byte bytes[4];
    png_save_uint_32(bytes, ((png_uint_32)(x + 1) << 16) | (png_uint_32)k);
    out[0] = (int)png_get_uint_16(bytes + 2);
    out[1] = (int)png_get_uint_16(bytes);
    png_structp p = png_create_write_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    if (!p)
        return 1;
    png_infop info = png_create_info_struct(p);
    if (!info) {
        png_destroy_write_struct(&p, NULL);
        return 2;
    }
    png_set_IHDR(p, info, (png_uint_32)x + 1, (png_uint_32)k + 1, 8, PNG_COLOR_TYPE_RGB,
                 PNG_INTERLACE_NONE, PNG_COMPRESSION_TYPE_BASE, PNG_FILTER_TYPE_BASE);
    out[2] = (int)png_get_image_width(p, info);
    out[3] = (int)png_get_image_height(p, info);
    png_destroy_write_struct(&p, &info);
    return 0;
}
