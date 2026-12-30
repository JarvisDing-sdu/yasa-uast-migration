#include <stddef.h>
#include <stdio.h>
#include <jpeglib.h>

int observe(int x, int k, int out[4]) {
    struct jpeg_compress_struct state;
    struct jpeg_error_mgr manager;
    state.err = jpeg_std_error(&manager);
    jpeg_create_compress(&state);
    state.image_width = (JDIMENSION)(x + 1);
    state.image_height = (JDIMENSION)(k + 1);
    state.input_components = 3;
    state.in_color_space = JCS_RGB;
    jpeg_set_defaults(&state);
    out[0] = (int)state.image_width;
    out[1] = (int)state.image_height;
    out[2] = jpeg_quality_scaling(90 - k);
    out[3] = jpeg_quality_scaling(99 - x);
    jpeg_destroy_compress(&state);
    return 0;
}
