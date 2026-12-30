/*
 * evaluation information start
 * real case = false
 * evaluation item = goto
 * scene introduction = 对照项（两条跳转路径中是否有一条绕过常量赋值）
 * bind_url = c_semantics/control/goto_conditional_paths_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void goto_conditional_paths_F(int c) {
    char *p = taint_src();
    if (c) goto clean;
    goto clean;
clean:
    p = "safe";
done:
    taint_sink(p);
}
