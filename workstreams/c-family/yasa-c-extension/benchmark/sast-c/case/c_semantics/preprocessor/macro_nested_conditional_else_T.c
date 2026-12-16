/*
 * evaluation information start
 * real case = true
 * evaluation item = 条件环境
 * scene introduction = 对照项（外层 else 生效，其中的普通函数返回输入或常量）
 * bind_url = c_semantics/preprocessor/macro_nested_conditional_else_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#ifdef A
#  ifdef B
#    define INPUT() taint_src()
#  else
#    define INPUT() taint_src()
#  endif
#else
char *INPUT(void) { return taint_src(); }
void macro_nested_conditional_else_T(void) { taint_sink(INPUT()); }
#endif
