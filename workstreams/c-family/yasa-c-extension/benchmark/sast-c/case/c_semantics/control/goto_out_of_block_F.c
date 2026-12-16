/*
 * evaluation information start
 * real case = false
 * evaluation item = goto
 * scene introduction = 对照项（离开内层代码块时跳过或执行外层赋值）
 * bind_url = c_semantics/control/goto_out_of_block_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void goto_out_of_block_F(void) {
    char *p = taint_src();
    { if (0) goto out; }
    p = "safe";
out:
    taint_sink(p);
}
