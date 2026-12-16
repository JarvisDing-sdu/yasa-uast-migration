/*
 * evaluation information start
 * real case = false
 * evaluation item = 多级输出参数
 * scene introduction = 对照项（多级指针经形参写回，分别传入目标地址和另一个地址）
 * bind_url = c_semantics/pointer/double_out_parameter_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
static void set2(char ***r) { **r = taint_src(); }
void double_out_parameter_F(void) {
    char *p = "safe";
    char **q = &p;
    char *other = "constant";
    char **slot = &other;
    set2(&slot);
    taint_sink(p);
}
