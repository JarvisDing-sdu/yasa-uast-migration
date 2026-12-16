/*
 * evaluation information start
 * real case = false
 * evaluation item = 格式串取参
 * scene introduction = 对照项（星号宽度占用一个参数，比较文本参数是否取自输入）
 * bind_url = c_semantics/libc/snprintf_star_width_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void snprintf_star_width_F(void) {
    char buf[64];
    snprintf(buf, sizeof buf, "%*s", 4, "constant");
    taint_sink(buf);
}
