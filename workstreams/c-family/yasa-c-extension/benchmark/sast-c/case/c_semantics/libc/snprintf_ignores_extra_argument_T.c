/*
 * evaluation information start
 * real case = true
 * evaluation item = 格式串取参
 * scene introduction = 对照项（相同实参被格式占位符使用，或因为没有占位符而被忽略）
 * bind_url = c_semantics/libc/snprintf_ignores_extra_argument_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void snprintf_ignores_extra_argument_T(void) {
    char buf[64];
    snprintf(buf, sizeof buf, "%s", taint_src());
    taint_sink(buf);
}
