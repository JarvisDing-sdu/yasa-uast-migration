/*
 * evaluation information start
 * real case = true
 * evaluation item = 库函数覆盖
 * scene introduction = 对照项（字符串覆盖时保留输入内容或改写成常量）
 * bind_url = c_semantics/libc/strcpy_overwrite_clears_taint_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void strcpy_overwrite_clears_taint_T(void) {
    char buf[64];
    snprintf(buf, sizeof buf, "%s", taint_src());
    strcpy(buf, taint_src());
    taint_sink(buf);
}
