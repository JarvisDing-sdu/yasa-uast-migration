/*
 * evaluation information start
 * real case = true
 * evaluation item = goto
 * scene introduction = 对照项（跳转直接进入中间标签或越过它）
 * bind_url = c_semantics/control/goto_skips_intermediate_label_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void goto_skips_intermediate_label_T(void) {
    goto unused;
unused:
    taint_sink(taint_src());
done:
    return;
}
