/*
 * evaluation information start
 * real case = false
 * evaluation item = 条件定义
 * scene introduction = 对照项（同一编译配置下交换两个函数定义所在的条件分支）
 * bind_url = c_semantics/preprocessor/conditional_duplicate_function_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#ifndef FEATURE
char *pick(void) { return "safe"; }
#else
char *pick(void) { return taint_src(); }
#endif
void conditional_duplicate_function_F(void) { taint_sink(pick()); }
