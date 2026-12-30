/*
 * evaluation information start
 * real case = false
 * evaluation item = 跨文件
 * scene introduction = 对照项（跨文件读取返回值，返回输入或独立常量）
 * bind_url = completeness/cross_file/cross_file_return_003_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
char *fetch_other(void);
void cross_file_return_003_F(void) {
    taint_sink(fetch_other());
}
