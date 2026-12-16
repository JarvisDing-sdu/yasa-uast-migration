/*
 * evaluation information start
 * real case = true
 * evaluation item = 格式串取参
 * scene introduction = 对照项（格式中的 %% 仅输出百分号，增加 %s 后才使用参数）
 * bind_url = c_semantics/libc/snprintf_percent_literal_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void snprintf_percent_literal_T(void) {
    char buf[64];
    snprintf(buf, sizeof buf, "100%% %s", taint_src());
    taint_sink(buf);
}
