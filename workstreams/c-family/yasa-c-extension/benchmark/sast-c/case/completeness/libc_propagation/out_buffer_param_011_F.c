/*
 * evaluation information start
 * real case = false
 * evaluation item = 库函数传播
 * scene introduction = 对照项（辅助函数写入原数组或另一数组，最终读取原数组）
 * bind_url = completeness/libc_propagation/out_buffer_param_011_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#include <string.h>
static void fill(char *dst) {
    strcpy(dst, taint_src());
}
void out_buffer_param_011_F(void) {
    char buf[64];
    char other[64];
    strcpy(buf, "constant");
    fill(other);
    taint_sink(buf);
}
