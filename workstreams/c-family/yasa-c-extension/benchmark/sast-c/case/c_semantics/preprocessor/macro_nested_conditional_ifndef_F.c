/*
 * evaluation information start
 * real case = false
 * evaluation item = 条件环境
 * scene introduction = 对照项（未定义 USE_SAFE 时进入同一函数，分别读取输入和常量）
 * bind_url = c_semantics/preprocessor/macro_nested_conditional_ifndef_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#ifdef A
#  ifdef B
#    define USE_SAFE 1
#  else
#    define USE_SAFE 2
#  endif
#endif
#ifndef USE_SAFE
void macro_nested_conditional_ifndef_F(void) { taint_sink("constant"); }
#endif
