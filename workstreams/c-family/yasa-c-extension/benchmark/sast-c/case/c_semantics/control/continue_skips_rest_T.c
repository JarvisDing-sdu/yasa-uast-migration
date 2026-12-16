/*
 * evaluation information start
 * real case = true
 * evaluation item = continue 传播
 * scene introduction = 对照项（循环内的赋值位于 continue 前或后）
 * bind_url = c_semantics/control/continue_skips_rest_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void continue_skips_rest_T(void) {
    char *p = "safe";
    for (int i = 0; i < 2; i++) { p = taint_src(); continue; }
    taint_sink(p);
}
