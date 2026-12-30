/*
 * evaluation information start
 * real case = false
 * evaluation item = 库函数传播
 * scene introduction = 对照项（同一格式模板，替换值分别为输入和常量）
 * bind_url = completeness/libc_propagation/sprintf_003_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#include <stdio.h>
void sprintf_003_F(void) {
    char buf[64];
    sprintf(buf, "ls %s", "constant");
    taint_sink(buf);
}
