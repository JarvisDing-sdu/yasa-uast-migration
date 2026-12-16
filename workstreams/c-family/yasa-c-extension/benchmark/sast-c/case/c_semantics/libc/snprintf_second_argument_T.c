/*
 * evaluation information start
 * real case = true
 * evaluation item = 格式串取参
 * scene introduction = 对照项（格式串有两个或一个占位符，比较第二个实参是否生效）
 * bind_url = c_semantics/libc/snprintf_second_argument_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void snprintf_second_argument_T(void) {
    char buf[64];
    snprintf(buf, sizeof buf, "%s%s", "safe", taint_src());
    taint_sink(buf);
}
