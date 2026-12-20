# 12 月 20 日首轮导出前约定

从已经按目标编译、尚未用 YASA 导出的项目中取样。用前一轮的源码归档及 Release 编译配置。目标清单以 Ninja 的对象构建命令与完整编译库的交集核对，保留同一文件的不同配置。先固定这些按源码选出的检查点，后续发现的新问题单列为探索性测试。

| 组别 | 构建目标 | 文件与要验证的行为 |
| --- | --- | --- |
| 开发 | libdeflate_static | zlib_compress.c 中 libdeflate_zlib_compress_bound 返回开销加上对下层函数调用的结果，参数依次为 c、in_nbytes。 |
| 开发 | Qhull user_eg3 | Coordinates.cpp 中 value(idx, defaultValue) 在 idx < 0 或 idx >= count() 时选默认值，另一支取当前对象的 idx 元素。append 在非空分支中用 c 初始化 p，向 coordinate_array 追加 *p++，要读旧地址。 |
| 开发 | FLAC++ | metadata.cpp 中 StreamInfo 读写 object_->data.stream_info 的 sample_rate、channels，各自写入 value，两个读取不能串字段。 |
| 开发 | glog | logging.cc 中 SetLogDestination 与 SetLogSymlink 的 log_destination 取 severity，接收者为返回对象的 fileobject_，实参分别为 base_filename 和 symlink_basename。 |
| 开发 | pugixml-static | pugixml.cpp 中 append_attribute 的非空分支依次写 tail 的 next、attr 的 prev、head 的 prev。空分支写 node 的首元素并让 attr 的 prev 指向自身。 |
| 开发 | OpenSubdiv osd_static_cpu | cpuVertexBuffer.cpp 中 UpdateData 的 memcpy 参数依次为带偏移的目的指针、src 和完整长度乘积。两个计数访问器分别返回 _numElements 和 _numVertices，BindCpuBuffer 返回 _cpuBuffer。 |
| 留出 | Leptonica leptonica | boxbasic.c 中 boxGetGeometry 先分别判空、清零四个输出位置，box 为空时提前返回，再按 px/py/pw/ph 各自写 x/y/w/h。 |
| 留出 | OpenEXR OpenEXR | IexBaseExc.cpp 中两种 BaseExc 赋值在排除自身后，分别复制或移动 _message 与 _stackTrace，返回 *this。核对右值重载的 move 输入。 |

以完整构建目标的每个编译单元为分母。要求输入一一对应、根节点 CompileUnit、语法诊断为零，核对单文件和批量导出。值来源、写入位置、选中分支、实参次序和求值次数不能丢。仅可保留说明过的非关键细节和无外部引用的表达式标识差别，任何未确认影响的缺口都单列。留出组到冻结后才运行，参与修复的项目不再计作独立验证。最小样例中采用普通数值与两处不同存储位置，比较读回结果，区分前端与消费端的偏差。
