/*
 * evaluation information start
 * real case = true
 * evaluation item = return 传播
 * scene introduction = 对照项（内层代码块能正常结束，或直接从函数返回）
 * bind_url = c_semantics/control/nested_return_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void nested_return_T(void) {
    { if (0) return; }
    taint_sink(taint_src());
}
