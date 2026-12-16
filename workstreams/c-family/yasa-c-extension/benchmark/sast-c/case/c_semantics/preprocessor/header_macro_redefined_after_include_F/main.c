/*
 * evaluation information start
 * real case = false
 * evaluation item = 头文件宏
 * scene introduction = 对照项（包含头文件后重新定义宏或保留原定义）
 * bind_url = c_semantics/preprocessor/header_macro_redefined_after_include_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#include "safe_input.h"
void header_macro_redefined_after_include_F(void) { taint_sink(INPUT()); }
