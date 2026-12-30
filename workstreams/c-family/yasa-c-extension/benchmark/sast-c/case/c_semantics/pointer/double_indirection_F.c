/*
 * evaluation information start
 * real case = false
 * evaluation item = 多级指针
 * scene introduction = 对照项（两次解引用写入，检查末端指针指向原变量还是独立变量）
 * bind_url = c_semantics/pointer/double_indirection_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void double_indirection_F(void) {
    char *p = "safe";
    char *other = "constant";
    char **q = &other;
    char ***r = &q;
    **r = taint_src();
    taint_sink(p);
}
