/*
 * evaluation information start
 * real case = false
 * evaluation item = 宏替换
 * scene introduction = 对照项（空可变参数展开时，宏传递实参或常量）
 * bind_url = c_semantics/preprocessor/macro_gnu_comma_paste_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#define SINK(s, ...) taint_sink("constant", ##__VA_ARGS__)
void macro_gnu_comma_paste_F(void) { SINK(taint_src()); }
