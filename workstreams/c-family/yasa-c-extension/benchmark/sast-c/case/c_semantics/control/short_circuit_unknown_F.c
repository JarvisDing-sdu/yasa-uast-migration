/*
 * evaluation information start
 * real case = false
 * evaluation item = 短路求值
 * scene introduction = 对照项（逻辑与的左侧取参数或恒假，比较右侧赋值是否可达）
 * bind_url = c_semantics/control/short_circuit_unknown_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void short_circuit_unknown_F(int c) {
    char *p = "safe";
    (c && 0) && (p = taint_src());
    taint_sink(p);
}
