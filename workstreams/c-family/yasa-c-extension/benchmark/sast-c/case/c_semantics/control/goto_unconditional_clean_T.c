/*
 * evaluation information start
 * real case = true
 * evaluation item = goto
 * scene introduction = 对照项（无条件跳转到常量赋值后或赋值处）
 * bind_url = c_semantics/control/goto_unconditional_clean_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void goto_unconditional_clean_T(void) {
    char *p = taint_src();
    goto done;
skipped:
    p = taint_src();
clean:
    p = "safe";
done:
    taint_sink(p);
}
