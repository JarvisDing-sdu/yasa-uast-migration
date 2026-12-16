/*
 * evaluation information start
 * real case = true
 * evaluation item = 短路求值
 * scene introduction = 对照项（逻辑或的左操作数决定是否执行右侧赋值）
 * bind_url = c_semantics/control/short_circuit_or_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void short_circuit_or_T(void) {
    char *p = "safe";
    0 || (p = taint_src());
    taint_sink(p);
}
