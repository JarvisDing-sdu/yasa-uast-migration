/*
 * evaluation information start
 * real case = false
 * evaluation item = goto
 * scene introduction = 对照项（跳到重新赋值之后或之前）
 * bind_url = c_semantics/control/goto_bypasses_sanitizing_assignment_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void goto_bypasses_sanitizing_assignment_F(void) {
    char *p = taint_src();
    goto unused;
unused:
    p = "safe";
done:
    taint_sink(p);
}
