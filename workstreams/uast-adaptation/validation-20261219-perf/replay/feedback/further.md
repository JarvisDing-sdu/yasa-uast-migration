# 第四批项目的首次检查

在第一次导出前固定 [归档哈希](further.txt)、[构建目标](build.sh)、proper 版 Engine 和下列源码预期。前 22 个目标只参与回归。四个新目标分别在所选编译数据库内逐条导出。只以主文件可见的函数事件作大范围对照，另将下列局部算法作为精细的检查点。项目名只用于定位测试文件。

| 目标 | 文件 | 按源码顺序检查的行为 |
| --- | --- | --- |
| Imath · Imath | src/Imath/ImathColorAlgo.cpp | hsv2rgb_d 的两个重载从不同的三个分量读入色相、饱和度和明度。色相等于 1 时清零，否则乘 6，再调用 floor。按 0–5 六个分支分别写 (val,t,p)、(q,val,p)、(p,val,t)、(p,q,val)、(t,p,val)、(val,p,q)，各自 break。两个返回对象分别接收三个坐标和四个通道，后者保留 hsv.a。 |
| Cap’n Proto · kj-async | c++/src/kj/timer.c++ | atTime 和 afterDelay 调用 newAdaptedPromise，第一个参数均为解引用 impl，第二个分别为 time 和 time + delay。timeoutToNextEvent 将闭包传给 nextEvent().map，按引用使用 start、unit、max，先判断到期返回 0，再求差、商和余数。超过上限返回 max，另一分支返回 result + roundUp。 |
| zlib-ng · zlib | compress.c | compress2 先读出 *destLen 再清零，初始化时传入 &stream 和 level。do-while 调用 deflate，按 sourceLen 选择 0 或 4。循环后将 stream.total_out 写回 *destLen，调用 deflateEnd，并按 err 是否为 1 返回 0 或原值。compress 原序转发四个参数，尾部追加 -1。按编译配置核对实际符号。 |
| GEOS · geos | src/geom/Envelope.cpp | centre 空包络返回 false，分别求两组端点的平均数，写入 x、y 后返回 true。intersection 提前判断空值和相交性后，按两个较大下界和两个较小上界求交，按 X 下界、X 上界、Y 下界、Y 上界调用 result.init。translate 的四个坐标分别加 transX、transX、transY、transY。 |

同时沿用 [C 操作](events.md) 和 [C++ 调用](calls.md) 的复核口径。抽样断言通过只表示这些特定行为得到保留。若首次发现偏差，记录首次结果，区分比较器、环境和转换原因，后续修改后沿用此批作为回归。
