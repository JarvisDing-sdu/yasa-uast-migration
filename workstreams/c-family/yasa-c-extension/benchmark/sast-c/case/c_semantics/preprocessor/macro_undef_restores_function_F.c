/*
 * evaluation information start
 * real case = false
 * evaluation item = 宏时序
 * scene introduction = 对照项（函数调用前取消或保留同名宏）
 * bind_url = c_semantics/preprocessor/macro_undef_restores_function_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#define taint_src() "safe"
void macro_undef_restores_function_F(void) { taint_sink(taint_src()); }
