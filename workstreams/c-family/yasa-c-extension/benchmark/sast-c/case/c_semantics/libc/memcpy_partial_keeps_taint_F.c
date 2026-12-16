/*
 * evaluation information start
 * real case = false
 * evaluation item = 库函数覆盖
 * scene introduction = 对照项（已写入输入，分别用常量覆盖开头两字节或整块数组）
 * bind_url = c_semantics/libc/memcpy_partial_keeps_taint_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void memcpy_partial_keeps_taint_F(void) {
    char buf[64];
    snprintf(buf, sizeof buf, "%s", taint_src());
    const char replacement[64] = "ab";
    memcpy(buf, replacement, sizeof buf);
    taint_sink(buf);
}
