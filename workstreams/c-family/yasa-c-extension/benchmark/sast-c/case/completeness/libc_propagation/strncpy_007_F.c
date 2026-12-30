/*
 * evaluation information start
 * real case = false
 * evaluation item = 库函数传播
 * scene introduction = 对照项（相同截断上限下复制输入或固定字符串）
 * bind_url = completeness/libc_propagation/strncpy_007_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#include <string.h>
void strncpy_007_F(void) {
    char buf[64];
    strncpy(buf, "constant", sizeof(buf) - 1);
    taint_sink(buf);
}
