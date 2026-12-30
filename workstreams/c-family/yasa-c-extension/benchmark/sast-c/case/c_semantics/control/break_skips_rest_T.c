/*
 * evaluation information start
 * real case = true
 * evaluation item = break 传播
 * scene introduction = 对照项（循环内的赋值位于 break 前或后）
 * bind_url = c_semantics/control/break_skips_rest_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void break_skips_rest_T(void) {
    char *p = "safe";
    for (;;) { p = taint_src(); break; }
    taint_sink(p);
}
