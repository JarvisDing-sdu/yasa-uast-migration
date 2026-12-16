#include <uv.h>

int observe(int x, int k, int out[4]) {
    char storage[4] = {(char)k, 0, 0, 0};
    uv_buf_t a = uv_buf_init(storage, (unsigned)x + 1);
    out[0] = a.base[0];
    out[1] = (int)a.len;
    uv_loop_t loop;
    if (uv_loop_init(&loop) != 0)
        return 1;
    int v = k;
    uv_loop_set_data(&loop, &v);
    out[2] = *(int *)uv_loop_get_data(&loop);
    v = x;
    out[3] = *(int *)uv_loop_get_data(&loop);
    return uv_loop_close(&loop);
}
