/*
 * evaluation information start
 * real case = false
 * evaluation item = 库函数传播
 * scene introduction = 对照项（复制相同字节数，源为输入或定长常量数组）
 * bind_url = completeness/libc_propagation/memcpy_006_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#include <string.h>
void memcpy_006_F(void) {
    char buf[64];
    char *t = taint_src();
    const char fixed[16] = "constant";
    memcpy(buf, fixed, 16);
    taint_sink(buf);
}
