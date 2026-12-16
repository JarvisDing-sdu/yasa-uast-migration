/*
 * evaluation information start
 * real case = true
 * evaluation item = 宏时序
 * scene introduction = 对照项（对象宏被重新定义后取输入或常量）
 * bind_url = c_semantics/preprocessor/macro_object_redefine_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#define CMD taint_src()
#undef CMD
#define CMD taint_src()
void macro_object_redefine_T(void) { taint_sink(CMD); }
