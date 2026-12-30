/*
 * evaluation information start
 * real case = false
 * evaluation item = 宏替换
 * scene introduction = 对照项（具名可变参数展开时，第二个替换值来自输入或常量）
 * bind_url = c_semantics/preprocessor/macro_gnu_named_variadic_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#define FORMAT(buf, fmt, args...) sprintf(buf, fmt, args)
void macro_gnu_named_variadic_F(void) {
    char cmd[256];
    FORMAT(cmd, "%s %s", "echo", "constant");
    taint_sink(cmd);
}
