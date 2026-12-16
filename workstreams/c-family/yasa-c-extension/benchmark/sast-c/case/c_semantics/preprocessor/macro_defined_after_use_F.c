/*
 * evaluation information start
 * real case = false
 * evaluation item = 宏时序
 * scene introduction = 对照项（函数式宏定义在调用后或调用前）
 * bind_url = c_semantics/preprocessor/macro_defined_after_use_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#define taint_src() "safe"
void macro_defined_after_use_F(void) { char *p = taint_src(); taint_sink(p); }
