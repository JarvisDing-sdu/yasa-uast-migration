/*
 * evaluation information start
 * real case = true
 * evaluation item = 条件定义
 * scene introduction = 对照项（同一平台下交换两个同名函数定义所在的条件分支）
 * bind_url = c_semantics/preprocessor/conditional_duplicate_platform_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#ifndef _WIN32
char *pick_platform(void) { return taint_src(); }
#else
char *pick_platform(void) { return "safe"; }
#endif
void conditional_duplicate_platform_T(void) { taint_sink(pick_platform()); }
