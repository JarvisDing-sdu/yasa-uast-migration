/*
 * evaluation information start
 * real case = false
 * evaluation item = 跨文件
 * scene introduction = 对照项（头文件内联函数直接使用参数，或先改写参数）
 * bind_url = completeness/cross_file/header_inline_002_F
 * evaluation information end
 */
#include "helper.h"
void header_inline_002_F(void) {
    helper_sink(taint_src());
}
